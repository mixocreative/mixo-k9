// The paint layer (DECISIONS D-COLOUR-1): the colour a person brushed onto the coat, per vertex of the breed's
// DETAIL mesh. Two shapes: dense while painting (r, g, b, a bytes for every vertex; a = 0 is bare coat), and
// sparse in the project (only the painted vertices, each with where it was at rest). The sparse one is what is
// saved, autosaved and sent to the export. Pure.
//
// What happens when the breed's model changes (D-REOPEN-2): the layer is keyed by `topologyRevision` and the
// vertex count. Same key (a compatible revision: same triangles): the paint is kept vertex for vertex. Another
// key: every new vertex takes the paint of the nearest OLD painted point within PAINT_TRANSFER_REACH_M, and
// the caller is told (`moved`) so the screen can say so. The layer carries each painted vertex's rest position
// for exactly this: the old model may no longer be on the site.
import { PAINT_TRANSFER_REACH_M } from '../limits';
import { buildPointGrid, findNearest } from './pointGrid';

export interface PaintLayer {
  /** The model the indices belong to (manifest `topologyRevision`) and its vertex count. */
  topologyRevision: string;
  vertexCount: number;
  /** The painted vertices, ascending. */
  indices: Uint32Array;
  /** r, g, b (sRGB bytes) and coverage a (0…255) per painted vertex. */
  rgba: Uint8Array;
  /** x, y, z per painted vertex: its rest position in metres, so the paint can find its place on another model. */
  points: Float32Array;
}

/** Dense to sparse. Output: null for a coat with no paint. */
export function packPaint(dense: Uint8Array, restPositions: Float32Array, topologyRevision: string): PaintLayer | null {
  const painted: number[] = [];
  for (let vertex = 0; vertex < dense.length / 4; vertex++) if (dense[vertex * 4 + 3] > 0) painted.push(vertex);
  if (painted.length === 0) return null;
  const layer: PaintLayer = { topologyRevision, vertexCount: dense.length / 4, indices: Uint32Array.from(painted), rgba: new Uint8Array(painted.length * 4), points: new Float32Array(painted.length * 3) };
  painted.forEach((vertex, n) => {
    layer.rgba.set(dense.subarray(vertex * 4, vertex * 4 + 4), n * 4);
    layer.points.set(restPositions.subarray(vertex * 3, vertex * 3 + 3), n * 3);
  });
  return layer;
}

/**
 * Sparse to dense, on the model that is loaded now. Output: r, g, b, a per vertex of that model, and `moved`:
 * true when the layer was painted on another model and was carried over by nearest point (see the top of the file).
 */
export function unpackPaint(layer: PaintLayer | null, restPositions: Float32Array, topologyRevision: string): { dense: Uint8Array; moved: boolean } {
  const vertexCount = restPositions.length / 3;
  const dense = new Uint8Array(vertexCount * 4);
  if (!layer || layer.indices.length === 0) return { dense, moved: false };
  if (layer.topologyRevision === topologyRevision && layer.vertexCount === vertexCount) {
    layer.indices.forEach((vertex, n) => dense.set(layer.rgba.subarray(n * 4, n * 4 + 4), vertex * 4));
    return { dense, moved: false };
  }
  const grid = buildPointGrid(layer.points, PAINT_TRANSFER_REACH_M);
  for (let vertex = 0; vertex < vertexCount; vertex++) {
    const from = findNearest(grid, restPositions[vertex * 3], restPositions[vertex * 3 + 1], restPositions[vertex * 3 + 2], PAINT_TRANSFER_REACH_M);
    if (from >= 0) dense.set(layer.rgba.subarray(from * 4, from * 4 + 4), vertex * 4);
  }
  return { dense, moved: true };
}

// ---- The saved form (project file, autosave). ----

/** What the project file holds. `format` names the byte layout of `data`; a new layout is a new name, and this one keeps reading. */
export interface SavedPaint {
  format: 'k9-paint-1';
  topologyRevision: string;
  vertexCount: number;
  count: number;
  /** min x, y, z then max x, y, z of the painted points, metres: the box their 16-bit places are shares of. */
  box: number[];
  /**
   * base64 of, per painted vertex in ascending order: the gap from the vertex before as a varint (the first
   * from −1, so always ≥ 1), r, g, b, a, then x, y, z as 16-bit little-endian shares of `box`.
   * About 11 bytes a painted vertex; a bare coat costs nothing.
   */
  data: string;
}

const toBase64 = (bytes: Uint8Array) => {
  let binary = '';
  // In chunks: String.fromCharCode(...whole array) overflows the call stack on a fully painted dog.
  for (let at = 0; at < bytes.length; at += 0x8000) binary += String.fromCharCode(...bytes.subarray(at, at + 0x8000));
  return btoa(binary);
};

export function encodePaint(layer: PaintLayer): SavedPaint {
  const count = layer.indices.length;
  const box = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity];
  for (let i = 0; i < layer.points.length; i++) {
    box[i % 3] = Math.min(box[i % 3], layer.points[i]);
    box[3 + (i % 3)] = Math.max(box[3 + (i % 3)], layer.points[i]);
  }
  const bytes: number[] = [];
  let before = -1;
  for (let n = 0; n < count; n++) {
    for (let gap = layer.indices[n] - before; ; gap >>>= 7) {
      bytes.push(gap > 127 ? (gap & 127) | 128 : gap);
      if (gap <= 127) break;
    }
    before = layer.indices[n];
    bytes.push(layer.rgba[n * 4], layer.rgba[n * 4 + 1], layer.rgba[n * 4 + 2], layer.rgba[n * 4 + 3]);
    for (let axis = 0; axis < 3; axis++) {
      const span = box[3 + axis] - box[axis];
      const share = span > 0 ? Math.round(((layer.points[n * 3 + axis] - box[axis]) / span) * 65535) : 0;
      bytes.push(share & 255, share >> 8);
    }
  }
  return { format: 'k9-paint-1', topologyRevision: layer.topologyRevision, vertexCount: layer.vertexCount, count, box, data: toBase64(Uint8Array.from(bytes)) };
}

/**
 * Input: whatever a project file holds under `colour.paint` (untrusted). Output: the layer, or null if it is
 * missing, of a format this version does not read, or does not add up (a cut file, an index past the mesh).
 * A layer that does not read is dropped whole: half a layer would paint the wrong vertices.
 */
export function decodePaint(raw: unknown): PaintLayer | null {
  const saved = raw as Partial<SavedPaint> | null;
  if (!saved || saved.format !== 'k9-paint-1' || typeof saved.data !== 'string' || typeof saved.topologyRevision !== 'string') return null;
  const { box } = saved;
  const [count, vertexCount] = [saved.count ?? 0, saved.vertexCount ?? 0];
  if (!Number.isInteger(count) || !Number.isInteger(vertexCount) || count < 1 || count > vertexCount) return null;
  if (!Array.isArray(box) || box.length !== 6 || !box.every((value) => typeof value === 'number' && Number.isFinite(value))) return null;
  let bytes: Uint8Array;
  try { bytes = Uint8Array.from(atob(saved.data), (char) => char.charCodeAt(0)); } catch { return null; }
  const layer: PaintLayer = { topologyRevision: saved.topologyRevision, vertexCount, indices: new Uint32Array(count), rgba: new Uint8Array(count * 4), points: new Float32Array(count * 3) };
  let [at, vertex] = [0, -1];
  for (let n = 0; n < count; n++) {
    let gap = 0;
    for (let shift = 0; ; shift += 7) {
      if (at >= bytes.length || shift > 28) return null;
      const byte = bytes[at++];
      gap += (byte & 127) * 2 ** shift;
      if (byte < 128) break;
    }
    vertex += gap;
    if (gap < 1 || vertex >= vertexCount || at + 10 > bytes.length) return null;
    layer.indices[n] = vertex;
    layer.rgba.set(bytes.subarray(at, at + 4), n * 4);
    for (let axis = 0; axis < 3; axis++) layer.points[n * 3 + axis] = box[axis] + ((bytes[at + 4 + axis * 2] | (bytes[at + 5 + axis * 2] << 8)) / 65535) * (box[3 + axis] - box[axis]);
    at += 10;
  }
  return at === bytes.length ? layer : null;
}
