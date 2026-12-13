// The brush (DECISIONS D-COLOUR-1): which vertices one dab reaches and how strongly, and what a stroke's dabs
// do to the paint layer. Pure: the viewport finds where the pointer hit (castRay.ts) and calls this.
// A dab spreads over the SURFACE, not through space: it walks from the hit along the mesh's edges and stops at
// the brush's edge, so a dab on an ear flap does not colour the cheek lying under it.
import { linearToSrgb8, srgb8ToLinear, type Rgb } from './mixCoatColour';

/** Each vertex's neighbours along an edge: neighbours[starts[v] … starts[v + 1]). */
export interface Adjacency { starts: Uint32Array; neighbours: Uint32Array }

/** Trap: a neighbour is listed once per triangle that holds the edge (twice on a closed mesh). The walk does not mind. */
export function buildAdjacency(indices: Uint32Array, vertexCount: number): Adjacency {
  const starts = new Uint32Array(vertexCount + 1);
  for (const vertex of indices) starts[vertex + 1] += 2;
  for (let vertex = 0; vertex < vertexCount; vertex++) starts[vertex + 1] += starts[vertex];
  const fill = starts.slice(0, -1);
  const neighbours = new Uint32Array(indices.length * 2);
  for (let t = 0; t < indices.length; t += 3) {
    for (let corner = 0; corner < 3; corner++) {
      const vertex = indices[t + corner];
      neighbours[fill[vertex]++] = indices[t + ((corner + 1) % 3)];
      neighbours[fill[vertex]++] = indices[t + ((corner + 2) % 3)];
    }
  }
  return { starts, neighbours };
}

export interface Dab { vertices: number[]; weights: number[] }

/**
 * Input: rest positions, the mesh's edges, the vertices to start from (the corners of the triangle that was
 * hit), the hit point, the brush radius (same unit as the positions) and its softness 0…1 (0 a hard edge, 1 a
 * falloff from the centre out). Output: every vertex the dab reaches, each with a weight in 0…1.
 * Trap: a brush smaller than the mesh's own spacing reaches no vertex at all. It then marks the one start
 * vertex nearest the hit, fully: the smallest mark the mesh can hold is one vertex and the faces round it.
 */
export function collectDab(positions: Float32Array, adjacency: Adjacency, seeds: readonly number[], centre: readonly [number, number, number], radius: number, softness: number): Dab {
  const distance = (vertex: number) => Math.hypot(positions[vertex * 3] - centre[0], positions[vertex * 3 + 1] - centre[1], positions[vertex * 3 + 2] - centre[2]);
  const inner = radius * (1 - softness);
  const dab: Dab = { vertices: [], weights: [] };
  const seen = new Set<number>(seeds);
  const queue = [...seeds];
  for (let next = 0; next < queue.length; next++) {
    const vertex = queue[next];
    const d = distance(vertex);
    if (d > radius) continue; // outside the brush: not painted, and the walk does not go on through it
    const t = d <= inner ? 1 : 1 - (d - inner) / (radius - inner);
    dab.vertices.push(vertex);
    dab.weights.push(t * t * (3 - 2 * t));
    for (let n = adjacency.starts[vertex]; n < adjacency.starts[vertex + 1]; n++) {
      const neighbour = adjacency.neighbours[n];
      if (!seen.has(neighbour)) { seen.add(neighbour); queue.push(neighbour); }
    }
  }
  if (!dab.weights.some((weight) => weight >= 0.5) && seeds.length > 0) {
    const nearest = seeds.reduce((best, seed) => (distance(seed) < distance(best) ? seed : best));
    const at = dab.vertices.indexOf(nearest);
    if (at >= 0) dab.weights[at] = 1;
    else { dab.vertices.push(nearest); dab.weights.push(1); }
  }
  return dab;
}

/**
 * A stroke in progress on a dense paint layer. Each vertex remembers what it was when the stroke began and the
 * strongest weight any dab of this stroke gave it, and is painted from those two: going over the same place
 * again in one stroke does not build up, so a soft edge stays soft however slowly the pointer moves.
 */
export interface Stroke {
  /** `colour` in linear light; null erases (back to the bare coat). */
  colour: Rgb | null;
  touched: Map<number, { before: [number, number, number, number]; weight: number }>;
}

export const beginStroke = (colour: Rgb | null): Stroke => ({ colour, touched: new Map() });

/** Lays one dab into `dense` (changed in place). Output: the vertices whose paint changed. */
export function applyDab(dense: Uint8Array, stroke: Stroke, dab: Dab): number[] {
  const changed: number[] = [];
  dab.vertices.forEach((vertex, n) => {
    const at = vertex * 4;
    let entry = stroke.touched.get(vertex);
    if (!entry) stroke.touched.set(vertex, (entry = { before: [dense[at], dense[at + 1], dense[at + 2], dense[at + 3]], weight: 0 }));
    if (dab.weights[n] <= entry.weight) return;
    const w = (entry.weight = dab.weights[n]);
    const [r0, g0, b0, a0] = entry.before;
    const alpha0 = a0 / 255;
    if (!stroke.colour) {
      dense[at + 3] = Math.round(alpha0 * (1 - w) * 255);
    } else {
      // "Over" in linear light: the new colour at weight w over what was painted before at its own coverage.
      const alpha = alpha0 + (1 - alpha0) * w;
      const old = [srgb8ToLinear(r0), srgb8ToLinear(g0), srgb8ToLinear(b0)];
      for (let channel = 0; channel < 3; channel++) dense[at + channel] = linearToSrgb8((old[channel] * alpha0 * (1 - w) + stroke.colour[channel] * w) / alpha);
      dense[at + 3] = Math.round(alpha * 255);
    }
    changed.push(vertex);
  });
  return changed;
}

/** True if the stroke left any vertex other than it found it: a stroke that changed nothing is no undo step. */
export function hasStrokeChanged(dense: Uint8Array, stroke: Stroke): boolean {
  for (const [vertex, { before }] of stroke.touched) if (before.some((byte, k) => byte !== dense[vertex * 4 + k])) return true;
  return false;
}

/** Takes the stroke back out of `dense` (a second finger landed: it was the start of a pinch, not a dab). Output: the vertices put back. */
export function cancelStroke(dense: Uint8Array, stroke: Stroke): number[] {
  for (const [vertex, { before }] of stroke.touched) dense.set(before, vertex * 4);
  return [...stroke.touched.keys()];
}
