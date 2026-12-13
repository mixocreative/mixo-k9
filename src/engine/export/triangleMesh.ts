// The mesh shape every export step hands to the next, with its bounds and the three vector helpers they share.
// Trap: nothing here knows the unit. Metres before scaleToPrintMm, millimetres after; names carry it (meshM, meshMm).

export type Vec3 = [number, number, number];

/** Indexed triangles: `positions` is x,y,z per vertex; `indices` is three vertex numbers per triangle. */
export interface TriangleMesh {
  positions: Float32Array;
  indices: Uint32Array;
}

export interface Bounds {
  min: Vec3;
  max: Vec3;
}

export const subtract = (a: Vec3, b: Vec3): Vec3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
export const dot = (a: Vec3, b: Vec3): number => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const cross = (a: Vec3, b: Vec3): Vec3 => [
  a[1] * b[2] - a[2] * b[1],
  a[2] * b[0] - a[0] * b[2],
  a[0] * b[1] - a[1] * b[0],
];

export function readVertex(positions: Float32Array, vertex: number): Vec3 {
  return [positions[vertex * 3], positions[vertex * 3 + 1], positions[vertex * 3 + 2]];
}

/** Trap: no positions gives min +Infinity and max -Infinity, so every extent is -Infinity, never 0. */
export function measureBounds(positions: Float32Array): Bounds {
  const min: Vec3 = [Infinity, Infinity, Infinity];
  const max: Vec3 = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < positions.length; i++) {
    const axis = i % 3;
    if (positions[i] < min[axis]) min[axis] = positions[i];
    if (positions[i] > max[axis]) max[axis] = positions[i];
  }
  return { min, max };
}

/** One mesh holding every input as a separate part; no vertices are merged. */
export function joinMeshes(...meshes: TriangleMesh[]): TriangleMesh {
  const positions = new Float32Array(meshes.reduce((sum, mesh) => sum + mesh.positions.length, 0));
  const indices = new Uint32Array(meshes.reduce((sum, mesh) => sum + mesh.indices.length, 0));
  let [vertexAt, cornerAt] = [0, 0];
  for (const mesh of meshes) {
    positions.set(mesh.positions, vertexAt * 3);
    mesh.indices.forEach((vertex, corner) => { indices[cornerAt + corner] = vertex + vertexAt; });
    vertexAt += mesh.positions.length / 3;
    cornerAt += mesh.indices.length;
  }
  return { positions, indices };
}
