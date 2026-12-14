// The pattern generator `stencil`, version 1 (spec §01 rule 8: a new generator version is a new file beside
// this one, never an edit here). A stencil is data from a catalogue pattern: colour slots, and layers that each
// say where one slot's colour goes with a mask built from the rig's bones, the body's box and seeded noise.
// Nothing here knows a breed: bones are named by the shared rig (D-RIG-2), places are shares of the body's box.
// Pure. Evaluated on the mesh's REST positions, so a pattern follows any fit and pose.
import type { MeshData } from '../../contracts/meshData';
import { measureBounds, type Bounds } from '../export/triangleMesh';
import { fractalNoise } from './noise';

/**
 * Where a layer's colour goes, 0…1 per vertex.
 * - bones: the share of the vertex's skin weight on these bones (a trailing * matches any ending: "front_paw*"),
 *   ramped from `from` (0) to `to` (1). Default 0.35…0.65.
 * - axis: a place in the body's box, ramped the same way. `y` 0 floor … 1 top; `z` 0 tail end … 1 nose end;
 *   `x` −1 right … 1 left; `side` 0 the midline … 1 the widest point. `from` above `to` covers the low side.
 * - region: a place the breed's author painted on the mesh (MeshData.regions), ramped like bones. It is the
 *   only mask that follows the breed's own shape: a blaze is on the face of a Pug and of a Greyhound alike. A
 *   mesh without the region gets nothing.
 * - near: a ball on the skin: its middle is the vertex nearest a bone's origin plus `offset` (body heights);
 *   `both` adds its mirror in X. 1 inside radius × (1 − soft), 0 at the radius.
 * - noise: seeded fractal noise, `scale` features per body height (each axis times `stretch`), ramped.
 * - all: every one (multiplied). any: the most of them. not: the rest.
 */
export type Mask =
  | { bones: string[]; from?: number; to?: number }
  | { region: string; from?: number; to?: number }
  | { axis: 'x' | 'y' | 'z' | 'side'; from: number; to: number }
  | { near: string; offset?: [number, number, number]; radius: number; soft?: number; both?: boolean }
  | { noise: { scale: number; stretch?: [number, number, number]; octaves?: number; from: number; to: number; seed?: number } }
  | { all: Mask[] }
  | { any: Mask[] }
  | { not: Mask };

export interface StencilSlot { id: string; name: { en: string; 'zh-Hant'?: string; ja?: string }; hex: string }

export interface StencilLayer {
  slot: string;
  mask: Mask;
  /** The most the layer covers, 0…1. Default 1. */
  opacity?: number;
  /** Bends every place the mask looks at by noise (`amount` in body heights, `scale` features per height), so an edge wanders as fur does. */
  warp?: { amount: number; scale: number };
}

export interface Stencil { slots: StencilSlot[]; layers: StencilLayer[] }

/** What a stencil reads from a mesh, worked out once per mesh. */
export interface StencilMesh {
  positions: Float32Array;
  joints: Uint16Array;
  weights: Float32Array;
  boneNames: string[];
  /** MeshData.regions, or none. */
  regions: Record<string, Float32Array>;
  /** x, y, z per bone: its origin at rest, model space. */
  boneOrigins: Float32Array;
  bounds: Bounds;
}

export function makeStencilMesh(mesh: MeshData): StencilMesh {
  const { names, inverseBinds } = mesh.skeleton;
  const boneOrigins = new Float32Array(names.length * 3);
  names.forEach((_, bone) => {
    // The bone's origin is where its inverse bind sends to zero: −M⁻¹t for the matrix's 3×3 part M and translation t.
    const m = inverseBinds.subarray(bone * 16, bone * 16 + 16);
    const [a, b, c, d, e, f, g, h, i] = [m[0], m[4], m[8], m[1], m[5], m[9], m[2], m[6], m[10]];
    const det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g);
    const [tx, ty, tz] = [m[12], m[13], m[14]];
    boneOrigins[bone * 3] = -((e * i - f * h) * tx + (c * h - b * i) * ty + (b * f - c * e) * tz) / det;
    boneOrigins[bone * 3 + 1] = -((f * g - d * i) * tx + (a * i - c * g) * ty + (c * d - a * f) * tz) / det;
    boneOrigins[bone * 3 + 2] = -((d * h - e * g) * tx + (b * g - a * h) * ty + (a * e - b * d) * tz) / det;
  });
  return { positions: mesh.positions, joints: mesh.joints, weights: mesh.weights, boneNames: names, boneOrigins, regions: mesh.regions ?? {}, bounds: measureBounds(mesh.positions) };
}

const ramp = (from: number, to: number, value: number) => {
  if (from === to) return value >= to ? 1 : 0;
  const t = Math.min(1, Math.max(0, (value - from) / (to - from)));
  return t * t * (3 - 2 * t);
};

const matchesBone = (pattern: string, name: string) => (pattern.endsWith('*') ? name.startsWith(pattern.slice(0, -1)) : name === pattern);

/** A mask as a function of (vertex, x, y, z): the place is passed apart from the vertex so a warp can bend it. */
type Sampler = (vertex: number, x: number, y: number, z: number) => number;

function compileMask(mask: Mask, mesh: StencilMesh, seed: number): Sampler {
  const { min, max } = mesh.bounds;
  const height = max[1] - min[1] || 1;
  if ('bones' in mask) {
    const wanted = mesh.boneNames.map((name) => mask.bones.some((pattern) => matchesBone(pattern, name)));
    const share = new Float32Array(mesh.positions.length / 3);
    for (let vertex = 0; vertex < share.length; vertex++) {
      let [on, total] = [0, 0];
      for (let k = vertex * 4; k < vertex * 4 + 4; k++) {
        total += mesh.weights[k];
        if (wanted[mesh.joints[k]]) on += mesh.weights[k];
      }
      share[vertex] = total > 0 ? on / total : 0;
    }
    const [from, to] = [mask.from ?? 0.35, mask.to ?? 0.65];
    return (vertex) => ramp(from, to, share[vertex]);
  }
  if ('region' in mask) {
    const painted = mesh.regions[mask.region];
    const [from, to] = [mask.from ?? 0.35, mask.to ?? 0.65];
    return painted ? (vertex) => ramp(from, to, painted[vertex]) : () => 0;
  }
  if ('axis' in mask) {
    const { axis, from, to } = mask;
    const halfWidth = Math.max(Math.abs(min[0]), Math.abs(max[0])) || 1;
    if (axis === 'y') return (_, _x, y) => ramp(from, to, (y - min[1]) / height);
    if (axis === 'z') return (_, _x, _y, z) => ramp(from, to, (z - min[2]) / (max[2] - min[2] || 1));
    if (axis === 'x') return (_, x) => ramp(from, to, x / halfWidth);
    return (_, x) => ramp(from, to, Math.abs(x) / halfWidth);
  }
  if ('near' in mask) {
    const bone = mesh.boneNames.indexOf(mask.near);
    if (bone < 0) return () => 0; // a breed without the bone has no such place (the item's `needs` should say so)
    const [ox, oy, oz] = mask.offset ?? [0, 0, 0];
    const aim = [mesh.boneOrigins[bone * 3] + ox * height, mesh.boneOrigins[bone * 3 + 1] + oy * height, mesh.boneOrigins[bone * 3 + 2] + oz * height];
    // The ball sits ON the skin: its middle is the vertex nearest the place aimed at. A place fixed in the air
    // was tuned on one breed and missed the next one's chest altogether (a Labrador's forechest is not where a
    // French Bulldog's is); this way a marking may land a little off on a new breed, but it always lands.
    // A place aimed at the midline takes the nearest skin ON the midline, so a chest patch or a blaze is the
    // same on both sides. (Taking the nearest vertex anywhere and moving it to x = 0 left the ball inside a
    // broad dog, marking nothing.)
    const midline = Math.abs(aim[0]) < height * 1e-4;
    const nearestVertex = (onMidline: boolean) => {
      let [best, nearest] = [-1, Infinity];
      for (let at = 0; at < mesh.positions.length; at += 3) {
        if (onMidline && Math.abs(mesh.positions[at]) > height * 0.02) continue;
        const d = Math.hypot(mesh.positions[at] - aim[0], mesh.positions[at + 1] - aim[1], mesh.positions[at + 2] - aim[2]);
        if (d < nearest) [best, nearest] = [at, d];
      }
      return best;
    };
    let centre = midline ? nearestVertex(true) : -1;
    if (centre < 0) centre = nearestVertex(false); // a mesh with no vertex on its midline
    const [cx, cy, cz] = centre < 0 ? aim : [mesh.positions[centre], mesh.positions[centre + 1], mesh.positions[centre + 2]];
    const radius = mask.radius * height;
    const inner = radius * (1 - (mask.soft ?? 0.5));
    return (_, x, y, z) => {
      const d = Math.hypot((mask.both ? Math.abs(x) : x) - (mask.both ? Math.abs(cx) : cx), y - cy, z - cz);
      return d <= inner ? 1 : ramp(radius, inner, d);
    };
  }
  if ('noise' in mask) {
    const { scale, stretch = [1, 1, 1], octaves = 2, from, to } = mask.noise;
    const k = scale / height;
    const noiseSeed = seed + (mask.noise.seed ?? 0) * 7919;
    return (_, x, y, z) => ramp(from, to, fractalNoise(x * k * stretch[0], y * k * stretch[1], z * k * stretch[2], noiseSeed, octaves));
  }
  if ('not' in mask) {
    const inner = compileMask(mask.not, mesh, seed);
    return (vertex, x, y, z) => 1 - inner(vertex, x, y, z);
  }
  const parts = ('all' in mask ? mask.all : mask.any).map((part) => compileMask(part, mesh, seed));
  if ('all' in mask) return (vertex, x, y, z) => parts.reduce((cover, part) => cover * part(vertex, x, y, z), 1);
  return (vertex, x, y, z) => parts.reduce((cover, part) => Math.max(cover, part(vertex, x, y, z)), 0);
}

/**
 * Input: one layer, the mesh, and the pattern's seed (Shuffle changes it). Output: the layer's coverage, 0…1
 * per vertex. Pure: the same inputs give the same coverage on every machine.
 */
export function evaluateStencilLayer(layer: StencilLayer, mesh: StencilMesh, seed: number): Float32Array {
  const sample = compileMask(layer.mask, mesh, seed);
  const height = mesh.bounds.max[1] - mesh.bounds.min[1] || 1;
  const opacity = layer.opacity ?? 1;
  const warp = layer.warp ? { reach: layer.warp.amount * height * 2, k: layer.warp.scale / height } : null;
  const cover = new Float32Array(mesh.positions.length / 3);
  for (let vertex = 0, at = 0; vertex < cover.length; vertex++, at += 3) {
    let [x, y, z] = [mesh.positions[at], mesh.positions[at + 1], mesh.positions[at + 2]];
    if (warp) {
      const [nx, ny, nz] = [x * warp.k, y * warp.k, z * warp.k];
      // Trap: |x| keeps the warp the same on both sides, so a symmetric mask stays symmetric (a real blaze is not
      // perfectly so, but a sock an inch higher on one leg reads as a bug).
      x += (fractalNoise(Math.abs(nx), ny, nz, seed + 11, 2) - 0.5) * warp.reach * Math.sign(x || 1);
      y += (fractalNoise(Math.abs(nx), ny, nz, seed + 23, 2) - 0.5) * warp.reach;
      z += (fractalNoise(Math.abs(nx), ny, nz, seed + 37, 2) - 0.5) * warp.reach;
    }
    cover[vertex] = sample(vertex, x, y, z) * opacity;
  }
  return cover;
}
