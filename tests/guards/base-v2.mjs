#!/usr/bin/env node
// Guard: base mesh v2 keeps its three fixed rules (research/base-mesh-v2-plan.md, D-BASE-2, D-SOCKET-1).
// Usage: node base-v2.mjs [root=.]
//  1. Skeleton: the bones make_base_v2.py built (blender/base_v2/base_v2.summary.json) have exactly the names
//     and parents of BONE_TABLE in blender/k9_panel.py (.L lines mirrored to .R); both lids pivot on the eye
//     bone's line, inside one eye radius ahead of its head (the corner line); five tail bones, each at
//     least spec.skeleton.minTailBoneMm long.
//  2. Sockets: each ring has the spec's vertex count, winds counter-clockwise seen from outside, starts at
//     the spec's vertex, and ear.R is ear.L's mirror vertex for vertex.
//  3. Budget: every piece within its row of spec.budget, the rows within totalQuads, all faces quads, the
//     shape keys within spec.morphs.maxMorphTargets.
//  4. Parts, once step 2 has written blender/base_v2/parts_v2.summary.json (see checkParts).
// Trap: the summary is the generator's output, so this reads the GEOMETRY it wrote (ring positions, bone
// ends) and recomputes each rule here; it never trusts the generator's own pass/fail.
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { report } from './lib.mjs';

const root = process.argv[2] ?? '.';
const read = (file) => readFileSync(path.join(root, file), 'utf8');
const problems = [];
const SUMMARY = 'blender/base_v2/base_v2.summary.json';
const SPEC = 'blender/base_v2/spec.json';
const PARTS = 'blender/base_v2/parts_v2.summary.json';

/** BONE_TABLE rows of k9_panel.py as [name, parent, head] with the .R lines added (expand_bone_table). */
function boneTable(text) {
  const block = text.match(/^BONE_TABLE = \[([\s\S]*?)^\]/m)?.[1] ?? '';
  const num = '(-?[\\d.]+)';
  const triple = `\\(${num},\\s*${num},\\s*${num}\\)`;
  const row = new RegExp(`\\("([^"]+)",\\s*(None|"[^"]+"),\\s*${triple}`, 'g');
  const side = (name) => (name?.endsWith('.L') ? `${name.slice(0, -2)}.R` : name);
  const out = [];
  for (const m of block.matchAll(row)) {
    const parent = m[2] === 'None' ? null : m[2].slice(1, -1);
    const head = [m[3], m[4], m[5]].map(Number);
    out.push([m[1], parent, head]);
    if (m[1].endsWith('.L')) out.push([side(m[1]), side(parent), [-head[0], head[1], head[2]]]);
  }
  return out;
}

const sub = (a, b) => a.map((x, i) => x - b[i]);
const dist = (a, b) => Math.hypot(...sub(a, b));
/** Newell normal of a closed polygon: its direction is the polygon's turn (right hand). */
function newell(ring) {
  const n = [0, 0, 0];
  ring.forEach((p, i) => {
    const q = ring[(i + 1) % ring.length];
    n[0] += (p[1] - q[1]) * (p[2] + q[2]);
    n[1] += (p[2] - q[2]) * (p[0] + q[0]);
    n[2] += (p[0] - q[0]) * (p[1] + q[1]);
  });
  return n;
}

function checkSkeleton(summary, spec, table) {
  const want = new Map(table.map(([n, p]) => [n, p]));
  const have = new Map(summary.bones.map(([n, p]) => [n, p]));
  if (!table.length) problems.push('blender/k9_panel.py: BONE_TABLE not found');
  for (const [n, p] of want) {
    if (!have.has(n)) problems.push(`skeleton: bone ${n} is in BONE_TABLE but not in the base`);
    else if (have.get(n) !== p) problems.push(`skeleton: bone ${n} has parent ${have.get(n)}, BONE_TABLE says ${p}`);
  }
  for (const n of have.keys()) if (!want.has(n)) problems.push(`skeleton: bone ${n} is in the base but not in BONE_TABLE`);
  const tableHead = new Map(table.map(([n, , h]) => [n, h]));
  const baseHead = new Map(summary.bones.map(([n, , h]) => [n, h]));
  const tableTail = new Map(table.map(([n, , , t]) => [n, t]));
  const baseTail = new Map(summary.bones.map(([n, , , t]) => [n, t]));
  // Both lids pivot on the eye's corner line, which crosses the gaze ahead of the ball's centre (face_v2 Traps):
  // a lid head must lie on the eye bone's line, ahead of its head by more than 0 and under one eye radius.
  const radius = spec.skeleton.eyeRadiusMm;
  for (const s of ['L', 'R']) {
    for (const lid of [`eyelid.upper.${s}`, `eyelid.lower.${s}`]) {
      for (const [where, heads, tails, unit, tol] of [['BONE_TABLE', tableHead, tableTail, 1000, 1e-6], ['the base', baseHead, baseTail, 1, 0.01]]) {
        const a = heads.get(lid);
        const h = heads.get(`eye.${s}`);
        const t = tails.get(`eye.${s}`);
        if (!a || !h || !t) continue;
        const g = t.map((x, i) => x - h[i]);
        const len = Math.hypot(...g);
        const d = a.map((x, i) => x - h[i]);
        const ahead = d.reduce((sum, x, i) => sum + x * g[i], 0) / len;
        const off = Math.hypot(...d.map((x, i) => x - (ahead * g[i]) / len));
        if (off * unit > tol * unit) problems.push(`skeleton: ${lid} is ${(off * unit).toFixed(3)} mm off eye.${s}'s line in ${where}`);
        else if (ahead <= 0 || ahead * unit >= radius) problems.push(`skeleton: ${lid} is ${(ahead * unit).toFixed(3)} mm ahead of eye.${s}'s head in ${where}, not inside (0, ${radius})`);
      }
    }
  }
  const tails = summary.bones.filter(([n]) => /^tail\.\d+$/.test(n));
  if (tails.length !== spec.skeleton.tailBones) problems.push(`skeleton: ${tails.length} tail bones, the spec says ${spec.skeleton.tailBones}`);
  for (const [n, , h, t] of tails) {
    if (dist(h, t) < spec.skeleton.minTailBoneMm) problems.push(`skeleton: ${n} is ${dist(h, t).toFixed(2)} mm, under ${spec.skeleton.minTailBoneMm} mm`);
  }
}

function checkSockets(summary, spec) {
  for (const [name, rule] of Object.entries(spec.sockets)) {
    const ring = summary.sockets[name]?.ring ?? [];
    if (ring.length !== rule.vertices) {
      problems.push(`socket ${name}: ${ring.length} vertices, the spec says ${rule.vertices}`);
      continue;
    }
    if (rule.mirrorOf) {
      const other = summary.sockets[rule.mirrorOf]?.ring ?? [];
      const off = Math.max(...ring.map((p, i) => (other[i] ? dist(p, [-other[i][0], other[i][1], other[i][2]]) : Infinity)));
      if (off > 0.01) problems.push(`socket ${name}: not ${rule.mirrorOf}'s mirror vertex for vertex (${off.toFixed(3)} mm off)`);
      continue;
    }
    const n = newell(ring);
    const out = summary.sockets[name].outward;
    if (n[0] * out[0] + n[1] * out[1] + n[2] * out[2] <= 0) problems.push(`socket ${name}: winds clockwise seen from outside`);
    const c = rule.corners;
    if (name === 'tail') {
      if (Math.abs(ring[0][0]) > 0.01 || Math.abs(ring[4][0]) > 0.01 || ring[0][2] <= ring[4][2]) problems.push('socket tail: vertex 0 is not the top midline vertex');
    } else if (!(ring[c[0]][2] > ring[c[1]][2] && ring[c[0]][1] < ring[c[3]][1])) {
      problems.push(`socket ${name}: vertex 0 is not the front-top corner`);
    }
  }
}

function checkBudget(summary, spec) {
  const { rows, withoutParts, totalQuads } = spec.budget;
  const limits = { ...rows, ...withoutParts };
  for (const [piece, n] of Object.entries(summary.pieces)) {
    if (!(piece in limits)) problems.push(`budget: piece ${piece} has no row in spec.json`);
    else if (n > limits[piece]) problems.push(`budget: ${piece} has ${n} quads, over its ${limits[piece]}`);
  }
  const sum = Object.values(rows).reduce((a, b) => a + b, 0);
  if (sum > totalQuads) problems.push(`budget: the rows sum to ${sum}, over ${totalQuads}`);
  if (summary.otherFaces) problems.push(`budget: ${summary.otherFaces} faces are not quads`);
  const counted = Object.values(summary.pieces).reduce((a, b) => a + b, 0);
  if (counted !== summary.quads) problems.push(`budget: the pieces count ${counted} quads, the mesh has ${summary.quads}`);
  if (summary.shapeKeys.length > spec.morphs.maxMorphTargets) problems.push(`budget: ${summary.shapeKeys.length} shape keys, over ${spec.morphs.maxMorphTargets}`);
}

// 4. Parts (step 2, blender/base_v2/parts_v2.summary.json): each part within its spec row (an ear part is
//    both ears), all quads, closed once merged on its socket, and nothing crossing inside it at rest.
function checkParts(parts, spec) {
  for (const [id, r] of Object.entries(parts.parts)) {
    const row = spec.budget.rows[id.startsWith('ear') ? 'ear-parts' : 'tail-part'];
    if (r.quads > row) problems.push(`part ${id}: ${r.quads} quads, over its row ${row}`);
    if (!r.allQuads) problems.push(`part ${id}: not all quads`);
    if (!r.closed) problems.push(`part ${id}: not closed on its socket`);
    if (r.crossings.rest.inside) problems.push(`part ${id}: ${r.crossings.rest.inside} crossings inside it at rest`);
  }
}

if (!existsSync(path.join(root, SUMMARY))) problems.push(`${SUMMARY} is missing: run blender/base_v2/make_base_v2.py`);
else {
  const summary = JSON.parse(read(SUMMARY));
  const spec = JSON.parse(read(SPEC));
  checkSkeleton(summary, spec, boneTable(read('blender/k9_panel.py')));
  checkSockets(summary, spec);
  checkBudget(summary, spec);
  if (existsSync(path.join(root, PARTS))) checkParts(JSON.parse(read(PARTS)), spec);
  console.log(`base v2: ${summary.bones.length} bones, ${Object.keys(summary.sockets).length} sockets, ${summary.quads} quads`);
}
report('base-v2', problems);
