// Thickens a thin ear to the print's minimum wall at export (DECISIONS D-EAR-4): the model keeps a true, thin
// ear, and only the millimetre copy that is written grows where the chosen print size would make it too thin. Pure.
import { cross, dot, readVertex, subtract, type TriangleMesh, type Vec3 } from './triangleMesh';

export interface ThickenedEars {
  /** The mesh with ear vertices moved; the input's positions are not changed, its triangles are shared. */
  mesh: TriangleMesh;
  /** The thinnest ear wall after thickening, mm, or null when the mask holds no closed ear to measure. */
  thinnestMm: number | null;
  /** How many vertices moved; 0 means the ears already met the rule at this size. */
  movedVertices: number;
}

const EPS_MM = 1e-4;
// A far wall faces back within about 60 degrees of straight against the ray (its normal along the ray).
const FAR_SHEET_COS = 0.5;

// Möller–Trumbore: distance along `dir` from `origin` to the triangle, or Infinity on a miss.
function hitDistance(origin: Vec3, dir: Vec3, a: Vec3, b: Vec3, c: Vec3): number {
  const e1 = subtract(b, a);
  const e2 = subtract(c, a);
  const p = cross(dir, e2);
  const det = dot(e1, p);
  if (Math.abs(det) < 1e-12) return Infinity;
  const s = subtract(origin, a);
  const u = dot(s, p) / det;
  if (u < 0 || u > 1) return Infinity;
  const q = cross(s, e1);
  const v = dot(dir, q) / det;
  if (v < 0 || u + v > 1) return Infinity;
  const t = dot(e2, q) / det;
  return t > EPS_MM ? t : Infinity;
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
 * The wall under each ear vertex: a ray from it straight inwards (against its normal) to the far side of the ear.
 * Infinity where the ray leaves without a hit (an open sheet, a vertex on a rim).
 * Trap: the triangles round the vertex itself are skipped, or the ray hits its own fan at t = 0.
 */
function measureWalls(positions: Float32Array, indices: Uint32Array, tris: number[], normals: Float32Array, vertices: number[]): Map<number, number> {
  const walls = new Map<number, number>();
  const corners = tris.map((t) => [0, 1, 2].map((k) => readVertex(positions, indices[t + k])) as [Vec3, Vec3, Vec3]);
  for (const v of vertices) {
    const origin = readVertex(positions, v);
    const inward: Vec3 = [-normals[v * 3], -normals[v * 3 + 1], -normals[v * 3 + 2]];
    let nearest = Infinity;
    tris.forEach((t, i) => {
      if (indices[t] === v || indices[t + 1] === v || indices[t + 2] === v) return;
      const [a, b, c] = corners[i];
      // Only the ear's far sheet, facing back against this one, is its wall. A ray also grazes the skin next to
      // it at the root crease or a fold (0.2 mm on every shipped breed): those faces lean the same way, not back.
      if (dot(cross(subtract(b, a), subtract(c, a)), inward) < Math.hypot(...cross(subtract(b, a), subtract(c, a))) * FAR_SHEET_COS) return;
      nearest = Math.min(nearest, hitDistance(origin, inward, a, b, c));
    });
    walls.set(v, nearest);
  }
  return walls;
}

/**
 * Input: the export mesh in millimetres, 1 per vertex that is ear skin (findOwnSkin over the ear bones), and the
 * thinnest wall the print allows, mm. Output: the thickened mesh, the thinnest wall left, how many vertices moved.
 * Each ear vertex whose wall is under the rule moves outwards along its normal by half the shortfall, so the two
 * sheets facing each other together make it up and the ear grows evenly about its middle.
 * Trap: both sheets move, not only the back one D-EAR-4 first named. "Back" is a different side on a bat ear
 * (behind) and a drop ear (away from the cheek), and halving costs a cupped ear only half the shortfall of its depth.
 * Trap: a thick ear is left vertex for vertex; only a print small enough to need it changes the file.
 * shortcut: one rule for the whole ear (the flap's); D-EAR-4's stronger root rule needs the root's height, which
 * the mask does not carry. And nothing eases the step at the mask's edge, where a moved root vertex meets an
 * unmoved skull one: the STL weld or the rebuild's union closes it. Add both if a print shows a weak or creased root.
 */
export function thickenEars(meshMm: TriangleMesh, ear: Uint8Array, minWallMm: number): ThickenedEars {
  const { positions, indices } = meshMm;
  const tris = listEarTriangles(indices, ear);
  const vertices = [...new Set(tris.flatMap((t) => [indices[t], indices[t + 1], indices[t + 2]]))];
  if (vertices.length === 0) return { mesh: meshMm, thinnestMm: null, movedVertices: 0 };

  const normals = readNormals(positions, indices, tris);
  const walls = measureWalls(positions, indices, tris, normals, vertices);
  const moved = new Float32Array(positions);
  let movedVertices = 0;
  for (const [v, wall] of walls) {
    if (!(wall < minWallMm)) continue;
    const step = (minWallMm - wall) / 2;
    for (let axis = 0; axis < 3; axis++) moved[v * 3 + axis] += normals[v * 3 + axis] * step;
    movedVertices++;
  }
  const mesh = movedVertices === 0 ? meshMm : { positions: moved, indices };
  const after = movedVertices === 0 ? walls : measureWalls(moved, indices, tris, readNormals(moved, indices, tris), vertices);
  const finite = [...after.values()].filter(Number.isFinite);
  return { mesh, thinnestMm: finite.length > 0 ? Math.min(...finite) : null, movedVertices };
}
