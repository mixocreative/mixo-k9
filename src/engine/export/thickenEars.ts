// Thickens a thin ear to the print's minimum wall at export (DECISIONS D-EAR-4): the model keeps a true, thin
// ear, and only the millimetre copy that is written grows where the chosen print size would make it too thin. Pure.
// Method and its traps: see thickenEars().
import { cross, dot, measureBounds, readVertex, subtract, type TriangleMesh, type Vec3 } from './triangleMesh';

export interface ThickenedEars {
  /** The mesh with ear vertices moved; the input's positions are not changed, its triangles are shared. */
  mesh: TriangleMesh;
  /** The thinnest ear wall after thickening, mm, or null when the mask holds no closed ear to measure. */
  thinnestMm: number | null;
  /** How many vertices moved; 0 means the ears already met the rule at this size. */
  movedVertices: number;
  /** The thinnest ear wall before any move, mm (same reading as thinnestMm), or null with none to measure. */
  thinnestBeforeMm: number | null;
}

const EPS_MM = 1e-4;
// A far wall faces back within about 60 degrees of straight against the vertex's normal, and lies within the
// same angle of straight behind it.
const FAR_SHEET_COS = 0.5;
// A wall thicker than this many rules is not looked for: it is thick enough, and the cast stays short.
const REACH_FACTOR = 2;
// How far a rim's ease reaches in rings, and the share of the neighbours' move kept per ring.
const MAX_EASE_RINGS = 6;
const EASE_PER_RING = 0.5;
const MAX_ROUNDS = 1;
// The share of the air gap in front of a vertex that its push may use up, when the surface across it is ear or skin.
const EAR_GAP_SHARE = 0.4;
const SKIN_GAP_SHARE = 0.03;
// Rings from the root whose walls are not read into the thinnest, and over which the push eases in (see rootRings).
const UNREAD_ROOT_RINGS = 4;
const RIM_READ_RINGS = 2;
const EASED_ROOT_RINGS = UNREAD_ROOT_RINGS + 1;
// Rounds of neighbour averaging on the normals and on the move: the detail mesh's wrinkles are finer than the
// push, and a push that follows each wrinkle's own normal folds the sheet through itself.
const SAME_SHEET_COS = 0.5;
const NORMAL_SMOOTH_ROUNDS = 3;
const PUSH_SMOOTH_ROUNDS = 3;

// Ericson's closest point on triangle abc to p ("Real-Time Collision Detection" 5.1.5).
function closestPoint(p: Vec3, a: Vec3, b: Vec3, c: Vec3): Vec3 {
  const [ab, ac, ap] = [subtract(b, a), subtract(c, a), subtract(p, a)];
  const [d1, d2] = [dot(ab, ap), dot(ac, ap)];
  if (d1 <= 0 && d2 <= 0) return a;
  const bp = subtract(p, b);
  const [d3, d4] = [dot(ab, bp), dot(ac, bp)];
  if (d3 >= 0 && d4 <= d3) return b;
  const vc = d1 * d4 - d3 * d2;
  const at = (origin: Vec3, edge: Vec3, k: number): Vec3 => [origin[0] + edge[0] * k, origin[1] + edge[1] * k, origin[2] + edge[2] * k];
  if (vc <= 0 && d1 >= 0 && d3 <= 0) return at(a, ab, d1 / (d1 - d3));
  const cp = subtract(p, c);
  const [d5, d6] = [dot(ab, cp), dot(ac, cp)];
  if (d6 >= 0 && d5 <= d6) return c;
  const vb = d5 * d2 - d1 * d6;
  if (vb <= 0 && d2 >= 0 && d6 <= 0) return at(a, ac, d2 / (d2 - d6));
  const va = d3 * d6 - d5 * d4;
  if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) return at(b, subtract(c, b), (d4 - d3) / (d4 - d3 + (d5 - d6)));
  const denom = 1 / (va + vb + vc);
  return at(at(a, ab, vb * denom), ac, vc * denom);
}

// The triangles that are not ear but lie within `reach` of the ear's box: the skin round its root and the other
// ear's side, which a push must not run into. One pass over the mesh, so the per-vertex scan stays short.
function listNearTriangles(positions: Float32Array, indices: Uint32Array, ear: Uint8Array, vertices: number[], reach: number): number[] {
  const box = measureBounds(Float32Array.from(vertices.flatMap((v) => [positions[v * 3], positions[v * 3 + 1], positions[v * 3 + 2]])));
  const near: number[] = [];
  for (let t = 0; t < indices.length; t += 3) {
    if (ear[indices[t]] && ear[indices[t + 1]] && ear[indices[t + 2]]) continue;
    const inside = [0, 1, 2].some((k) => [0, 1, 2].every((axis) => {
      const x = positions[indices[t + k] * 3 + axis];
      return x >= box.min[axis] - reach && x <= box.max[axis] + reach;
    }));
    if (inside) near.push(t);
  }
  return near;
}

function listEarTriangles(indices: Uint32Array, ear: Uint8Array): number[] {
  const tris: number[] = [];
  for (let t = 0; t < indices.length; t += 3) if (ear[indices[t]] && ear[indices[t + 1]] && ear[indices[t + 2]]) tris.push(t);
  return tris;
}

// Area-weighted outward normal per vertex, from the ear's own triangles only.
function readNormals(positions: Float32Array, indices: Uint32Array, tris: number[]): Float32Array {
  const normals = new Float32Array(positions.length);
  for (const t of tris) {
    const [a, b, c] = [0, 1, 2].map((k) => readVertex(positions, indices[t + k]));
    const n = cross(subtract(b, a), subtract(c, a));
    for (let k = 0; k < 3; k++) for (let axis = 0; axis < 3; axis++) normals[indices[t + k] * 3 + axis] += n[axis];
  }
  for (let v = 0; v < normals.length; v += 3) {
    const length = Math.hypot(normals[v], normals[v + 1], normals[v + 2]) || 1;
    for (let axis = 0; axis < 3; axis++) normals[v + axis] /= length;
  }
  return normals;
}

/**
 * The wall under each ear vertex: the distance to the nearest point of the ear's far sheet, a surface facing back
 * against this vertex's normal and lying behind it. Infinity where there is none within `reach` (a rim, where the
 * sheets meet and no sheet lies behind).
 * Why the nearest point and not a ray along the normal: a cupped ear's far sheet is slanted to the normal, a ray
 * leaves through the gap beside it, and half the vertices of every shipped ear read no wall at all.
 * Trap: the triangles round the vertex itself are skipped, or its own fan is the nearest surface at 0.
 * `reach` bounds the search: a wall thicker than the rule needs no exact number, and it makes the scan cheap.
 */
function measureWalls(positions: Float32Array, indices: Uint32Array, tris: number[], normals: Float32Array, vertices: number[], reach: number, gaps?: Map<number, number>, earTriCount = tris.length): Map<number, number> {
  const walls = new Map<number, number>();
  const corners = tris.map((t) => [0, 1, 2].map((k) => readVertex(positions, indices[t + k])) as [Vec3, Vec3, Vec3]);
  // Per triangle: its facing and a bounding sphere, so most of them are dropped by one distance test.
  const facing = corners.map(([a, b, c]) => {
    const n = cross(subtract(b, a), subtract(c, a));
    const length = Math.hypot(...n) || 1;
    return [n[0] / length, n[1] / length, n[2] / length] as Vec3;
  });
  const sphere = corners.map(([a, b, c]) => {
    const centre: Vec3 = [(a[0] + b[0] + c[0]) / 3, (a[1] + b[1] + c[1]) / 3, (a[2] + b[2] + c[2]) / 3];
    const radius = Math.max(...[a, b, c].map((p) => Math.hypot(p[0] - centre[0], p[1] - centre[1], p[2] - centre[2])));
    return { centre, radius };
  });
  for (const v of vertices) {
    const origin = readVertex(positions, v);
    const normal: Vec3 = [normals[v * 3], normals[v * 3 + 1], normals[v * 3 + 2]];
    let [nearest, openEar, openSkin] = [Infinity, Infinity, Infinity];
    tris.forEach((t, i) => {
      if (indices[t] === v || indices[t + 1] === v || indices[t + 2] === v) return;
      const { centre, radius } = sphere[i];
      if (Math.hypot(centre[0] - origin[0], centre[1] - origin[1], centre[2] - origin[2]) > reach + radius) return;
      // Only a surface facing back against this one counts, and it is a wall (the ear's far sheet) when it lies
      // behind the vertex, a gap (air between two folds of the ear, a root crease) when it lies in front. The skin
      // beside it, leaning the same way, is neither.
      if (dot(facing[i], normal) > -FAR_SHEET_COS) return;
      const [a, b, c] = corners[i];
      const to = subtract(origin, closestPoint(origin, a, b, c));
      const distance = Math.hypot(...to);
      const along = dot(to, normal);
      if (i < earTriCount && distance > EPS_MM && along > distance * FAR_SHEET_COS) nearest = Math.min(nearest, distance);
      else if (distance > EPS_MM && along < -distance * FAR_SHEET_COS) {
        if (i < earTriCount) openEar = Math.min(openEar, distance);
        else openSkin = Math.min(openSkin, distance);
      }
    });
    walls.set(v, nearest <= reach ? nearest : Infinity);
    // The ear across a gap pushes too, so each takes less of it; skin stays put, so it can be used up nearer.
    gaps?.set(v, Math.min(openEar * EAR_GAP_SHARE, openSkin * SKIN_GAP_SHARE));
  }
  return walls;
}

// Which ear vertices share a triangle edge, as local lists keyed by vertex number.
function listNeighbours(indices: Uint32Array, tris: number[]): Map<number, number[]> {
  const next = new Map<number, Set<number>>();
  const link = (a: number, b: number) => (next.get(a) ?? next.set(a, new Set()).get(a)!).add(b);
  for (const t of tris) for (let k = 0; k < 3; k++) {
    const [a, b] = [indices[t + k], indices[t + ((k + 1) % 3)]];
    link(a, b);
    link(b, a);
  }
  return new Map([...next].map(([v, set]) => [v, [...set]]));
}

/**
 * One round of the push. Input: the ear as it is now. Output: per vertex the move (x, y, z), and the thinnest wall
 * read before it. A vertex with a far sheet under it moves along its normal by half what its wall lacks, so the
 * two sheets together make up the rule about their middle. A vertex with none (a rim, where the sheets meet at an
 * edge and a ray along the normal slides off) takes the mean move of the neighbours that are one ring nearer a
 * measured vertex, halved per ring: the two sheets' moves are opposite, so they cancel at the rim itself and the
 * rim stays closed, and the ear eases to nothing there.
 */
// Replaces each vertex's vector by the mean of itself and its neighbours', `rounds` times, counting only the
// neighbours that face the same way (`facing`, the unsmoothed normals): the ear is a shell about a millimetre thick,
// so averaging across a rim mixes the two sheets, whose pushes are opposite, and turns a sheet's push toward the other.
function smoothVectors(values: Map<number, Vec3>, neighbours: Map<number, number[]>, rounds: number, facing: Float32Array): Map<number, Vec3> {
  let current = values;
  for (let r = 0; r < rounds; r++) {
    const next = new Map<number, Vec3>();
    for (const [v, own] of current) {
      const sum: Vec3 = [own[0], own[1], own[2]];
      let count = 1;
      for (const w of neighbours.get(v) ?? []) {
        const other = current.get(w);
        if (!other) continue;
        if (facing[v * 3] * facing[w * 3] + facing[v * 3 + 1] * facing[w * 3 + 1] + facing[v * 3 + 2] * facing[w * 3 + 2] < SAME_SHEET_COS) continue;
        for (let axis = 0; axis < 3; axis++) sum[axis] += other[axis];
        count++;
      }
      next.set(v, [sum[0] / count, sum[1] / count, sum[2] / count]);
    }
    current = next;
  }
  return current;
}

/**
 * Rings from the ear's root: 0 for a vertex on an edge only one ear triangle uses (the cut where the ear meets the
 * skull), 1 for its neighbours, and so on. Walls in the first rings are not read: the skin closes them, and
 * they sit a fraction of a millimetre from the far sheet's own root vertices, which are held still.
 */
function rootRings(indices: Uint32Array, tris: number[], neighbours: Map<number, number[]>): Map<number, number> {
  const uses = new Map<string, number>();
  const key = (a: number, b: number) => (a < b ? `${a}_${b}` : `${b}_${a}`);
  for (const t of tris) for (let k = 0; k < 3; k++) {
    const id = key(indices[t + k], indices[t + ((k + 1) % 3)]);
    uses.set(id, (uses.get(id) ?? 0) + 1);
  }
  const ring = new Map<number, number>();
  let front: number[] = [];
  for (const [id, count] of uses) if (count === 1) for (const v of id.split('_').map(Number)) if (!ring.has(v)) { ring.set(v, 0); front.push(v); }
  for (let depth = 1; front.length > 0 && depth <= UNREAD_ROOT_RINGS; depth++) {
    const next: number[] = [];
    for (const v of front) for (const w of neighbours.get(v) ?? []) if (!ring.has(w)) { ring.set(w, depth); next.push(w); }
    front = next;
  }
  return ring;
}

function planPush(positions: Float32Array, indices: Uint32Array, tris: number[], earTriCount: number, vertices: number[], neighbours: Map<number, number[]>, rings: Map<number, number>, minWallMm: number) {
  const normals = readNormals(positions, indices, tris.slice(0, earTriCount));
  const raw = Float32Array.from(normals);
  const smooth = smoothVectors(new Map(vertices.map((v) => [v, [normals[v * 3], normals[v * 3 + 1], normals[v * 3 + 2]] as Vec3])), neighbours, NORMAL_SMOOTH_ROUNDS, raw);
  for (const [v, n] of smooth) {
    const length = Math.hypot(...n) || 1;
    for (let axis = 0; axis < 3; axis++) normals[v * 3 + axis] = n[axis] / length;
  }
  const gaps = new Map<number, number>();
  const walls = measureWalls(positions, indices, tris, normals, vertices, minWallMm * REACH_FACTOR, gaps, earTriCount);
  const push = new Map<number, Vec3>();
  let ring: number[] = [];
  let thinnest = Infinity;
  // Where the sheets meet (no wall) the ear tapers to a closed edge: walls within RIM_READ_RINGS of it are the
  // taper, not the ear's thickness, and are not read into the thinnest.
  const taper = new Set<number>([...rings.keys()]);
  let edge = vertices.filter((v) => !Number.isFinite(walls.get(v)!));
  edge.forEach((v) => taper.add(v));
  for (let depth = 0; depth < RIM_READ_RINGS; depth++) {
    edge = edge.flatMap((v) => (neighbours.get(v) ?? []).filter((w) => !taper.has(w)));
    edge.forEach((w) => taper.add(w));
  }
  for (const [v, wall] of walls) {
    if (!Number.isFinite(wall)) continue;
    if (!taper.has(v)) thinnest = Math.min(thinnest, wall);
    // Trap: a push also closes the air in front of the vertex (a fold of the ear, the crease at its root, the skin
    // beside it), so it takes at most a share of that gap (measureWalls).
    const step = Math.min(Math.max(0, minWallMm - wall) / 2, gaps.get(v)!);
    push.set(v, [normals[v * 3] * step, normals[v * 3 + 1] * step, normals[v * 3 + 2] * step]);
    ring.push(v);
  }
  for (let depth = 1; ring.length > 0 && depth <= MAX_EASE_RINGS; depth++) {
    const found: number[] = [];
    for (const v of vertices) {
      if (push.has(v)) continue;
      const near = (neighbours.get(v) ?? []).filter((w) => push.has(w) && ring.includes(w));
      if (near.length === 0) continue;
      const sum: Vec3 = [0, 0, 0];
      for (const w of near) for (let axis = 0; axis < 3; axis++) sum[axis] += push.get(w)![axis] / near.length;
      found.push(v);
      push.set(v, [sum[0] * EASE_PER_RING, sum[1] * EASE_PER_RING, sum[2] * EASE_PER_RING]);
    }
    ring = found;
  }
  // The root is held and the rings next to it eased in: a push there runs into the skin the ear grows from.
  const smoothed = smoothVectors(push, neighbours, PUSH_SMOOTH_ROUNDS, raw);
  for (const [v, ring] of rings) {
    const p = smoothed.get(v);
    if (p) smoothed.set(v, [p[0] * (ring / EASED_ROOT_RINGS), p[1] * (ring / EASED_ROOT_RINGS), p[2] * (ring / EASED_ROOT_RINGS)]);
  }
  return { push: smoothed, thinnest };
}

/**
 * Input: the export mesh in millimetres, 1 per vertex that is ear skin (findOwnSkin over the ear bones), and the
 * thinnest wall the print allows, mm. Output: the thickened mesh, the thinnest wall left (read on the vertices
 * that have a far sheet under them; a rim has none), how many vertices moved.
 * Method (D-EAR-4): one round of planPush (MAX_ROUNDS; three were tried and made the crossings worse), then a re-read. Every sheet moves, so the ear grows about its middle surface.
 * Trap: both sheets move, not only the back one D-EAR-4 first named. "Back" is a different side on a bat ear
 * (behind) and a drop ear (away from the cheek), and halving costs a cupped ear only half the shortfall of its depth.
 * Trap: moving each vertex along its own normal alone leaves a rim as it was: there the two sheets meet at an
 * edge and the averaged normal lies along the sheet, so nothing parts them. The ease in planPush is what does.
 * Trap: a thick ear is left vertex for vertex; only a print small enough to need it changes the file.
 * NOT WIRED into the export, on purpose (D-EAR-4): on the 22 shipped breeds at an 80 mm print against a 2.5 mm rule the
 * thinnest read after is 0.02-1.22 mm (before 0.06-0.32), under the 0.9 x rule bar, and great-dane and greyhound gain
 * 42-44 self-intersections. The ear is a ~0.5 mm shell folded against itself and the skin, so the air gaps cap the push.
 * shortcut: one rule for the whole ear (the flap's); D-EAR-4's stronger root rule needs the root's height, which
 * the mask does not carry. And nothing eases the step at the mask's edge, where a moved root vertex meets an
 * unmoved skull one: the STL weld or the rebuild's union closes it. Add both if a print shows a weak or creased root.
 * shortcut: the cast is brute force over the ear's triangles (a sphere test drops most). Add a grid if an ear
 * with far more triangles than the shipped breeds' ever shows up slow.
 */
export function thickenEars(meshMm: TriangleMesh, ear: Uint8Array, minWallMm: number): ThickenedEars {
  const { indices } = meshMm;
  const tris = listEarTriangles(indices, ear);
  const vertices = [...new Set(tris.flatMap((t) => [indices[t], indices[t + 1], indices[t + 2]]))];
  if (vertices.length === 0) return { mesh: meshMm, thinnestMm: null, movedVertices: 0, thinnestBeforeMm: null };

  const neighbours = listNeighbours(indices, tris);
  const scene = [...tris, ...listNearTriangles(meshMm.positions, indices, ear, vertices, minWallMm * REACH_FACTOR)];
  const rings = rootRings(indices, tris, neighbours);
  let positions = meshMm.positions;
  const moved = new Set<number>();
  let [thinnest, before] = [Infinity, Infinity];
  for (let round = 0; round < MAX_ROUNDS; round++) {
    const plan = planPush(positions, indices, scene, tris.length, vertices, neighbours, rings, minWallMm);
    thinnest = plan.thinnest;
    if (round === 0) before = thinnest;
    if (!(thinnest < minWallMm - EPS_MM)) break;
    if (positions === meshMm.positions) positions = new Float32Array(positions);
    for (const [v, p] of plan.push) {
      if (Math.hypot(...p) < EPS_MM) continue;
      // Trap: a vertex never travels more than half the rule from where the model put it. A wall that reads ~0
      // (two sheets in contact, a sliver at a fold) would otherwise be pushed by the whole rule every round.
      const total: Vec3 = [0, 1, 2].map((axis) => positions[v * 3 + axis] - meshMm.positions[v * 3 + axis] + p[axis]) as Vec3;
      const keep = Math.min(1, minWallMm / 2 / (Math.hypot(...total) || 1));
      for (let axis = 0; axis < 3; axis++) positions[v * 3 + axis] = meshMm.positions[v * 3 + axis] + total[axis] * keep;
      moved.add(v);
    }
  }
  const finite = (x: number) => (Number.isFinite(x) ? x : null);
  if (moved.size === 0) return { mesh: meshMm, thinnestMm: finite(thinnest), movedVertices: 0, thinnestBeforeMm: finite(before) };
  // One last read of the finished ear: the loop's own reading is of the round before the last move.
  const last = planPush(positions, indices, scene, tris.length, vertices, neighbours, rings, minWallMm);
  return { mesh: { positions, indices }, thinnestMm: finite(last.thinnest), movedVertices: moved.size, thinnestBeforeMm: finite(before) };
}
