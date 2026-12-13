// Finds where a ray first meets a mesh from the outside: the pointer's hit on the dog (brush, eyedropper).
// Pure, and run on the positions the ENGINE resolved (resolveDogState), not on what the GPU drew, so the hit is
// on the same posed, fitted dog the export makes.

export interface RayHit {
  /** The triangle's number (its corners are indices[3t … 3t + 2]) and the distance along the ray. */
  triangle: number;
  distance: number;
  /** The hit as shares of the triangle's three corners; they add up to 1. */
  weights: [number, number, number];
}

/**
 * Input: positions and indices, the ray's origin and direction (any length). Output: the nearest hit on a face
 * turned toward the origin, or null. Faces seen from behind are skipped, so a ray never paints the inside.
 * shortcut: every triangle is tested (Möller–Trumbore), about 1 ms per 100 000 on a desktop. Put a grid or a
 * BVH under it when a mesh of several hundred thousand triangles makes a stroke lag on a phone.
 */
export function castRay(positions: Float32Array, indices: Uint32Array, origin: readonly number[], direction: readonly number[]): RayHit | null {
  const [ox, oy, oz] = origin;
  const [dx, dy, dz] = direction;
  let best: RayHit | null = null;
  let nearest = Infinity;
  for (let t = 0; t < indices.length; t += 3) {
    const [a, b, c] = [indices[t] * 3, indices[t + 1] * 3, indices[t + 2] * 3];
    const [e1x, e1y, e1z] = [positions[b] - positions[a], positions[b + 1] - positions[a + 1], positions[b + 2] - positions[a + 2]];
    const [e2x, e2y, e2z] = [positions[c] - positions[a], positions[c + 1] - positions[a + 1], positions[c + 2] - positions[a + 2]];
    const [px, py, pz] = [dy * e2z - dz * e2y, dz * e2x - dx * e2z, dx * e2y - dy * e2x];
    const det = e1x * px + e1y * py + e1z * pz;
    if (det <= 0) continue; // seen from behind, or edge-on
    const [sx, sy, sz] = [ox - positions[a], oy - positions[a + 1], oz - positions[a + 2]];
    const u = (sx * px + sy * py + sz * pz) / det;
    if (u < 0 || u > 1) continue;
    const [qx, qy, qz] = [sy * e1z - sz * e1y, sz * e1x - sx * e1z, sx * e1y - sy * e1x];
    const v = (dx * qx + dy * qy + dz * qz) / det;
    if (v < 0 || u + v > 1) continue;
    const distance = (e2x * qx + e2y * qy + e2z * qz) / det;
    if (distance <= 0 || distance >= nearest) continue;
    nearest = distance;
    best = { triangle: t / 3, distance, weights: [1 - u - v, u, v] };
  }
  return best;
}
