// Samples the volume a mesh encloses as a grid of signed distances (spec §07 "Posed self-intersection"): the
// field resolveSelfIntersection.ts hands to Manifold's levelSet to rebuild a folded dog as one solid.
import { SDF_BAND_VOXELS } from '../limits';
import { measureBounds, type TriangleMesh, type Vec3 } from './triangleMesh';

/** Signed distances at the nodes of a regular grid. Node (i, j, k) is at `origin + (i, j, k) * voxel`. */
export interface DistanceGrid {
  origin: Vec3;
  /** Node spacing, in the mesh's unit. */
  voxel: number;
  /** Nodes along x, y, z. */
  size: [number, number, number];
  /** Distance to the surface in the mesh's unit, positive INSIDE, at index i + size[0] * (j + size[1] * k). */
  values: Float32Array;
}

/**
 * Marks the nodes inside the mesh. Each node column (one x, y; running along +Z) is cut by the triangles above
 * it; walking up the column, a face seen from behind (normal pointing down) adds one and a face seen from the
 * front takes one away. A node is inside where that count is not zero.
 *
 * Trap: NOT parity. Where the thigh is pushed into the belly a point is inside two skins and its count is 2;
 * parity would call that outside and hollow the overlap out. Non-zero is what makes this a union.
 * Trap: a node exactly under a shared edge must be given to exactly one of the two triangles, or the column
 * gains or loses a crossing and fills to the top of the grid. Hence the half-open tests (`<=` on one side, `<`
 * on the other) and the edge crossing computed from the edge's own ends in one fixed order, so both triangles
 * get the same number.
 */
function markInside({ positions, indices }: TriangleMesh, { origin, voxel, size }: Omit<DistanceGrid, 'values'>): Uint8Array {
  const [nx, ny, nz] = size;
  const [ox, oy, oz] = origin;
  // Where the edge p-q crosses the row y, or NaN if it does not. Ends are ordered so p-q and q-p agree exactly.
  const crossRow = (px: number, py: number, qx: number, qy: number, y: number): number => {
    if (py <= y === qy <= y) return NaN;
    return py < qy ? px + ((y - py) / (qy - py)) * (qx - px) : qx + ((y - qy) / (py - qy)) * (px - qx);
  };

  // Called twice with the same triangles: once to count the crossings of each column, once to store them.
  const eachCrossing = (emit: (column: number, z: number, step: number) => void): void => {
    for (let t = 0; t < indices.length; t += 3) {
      const [a, b, c] = [indices[t] * 3, indices[t + 1] * 3, indices[t + 2] * 3];
      const [ax, ay, az, bx, by, bz, cx, cy, cz] = [positions[a], positions[a + 1], positions[a + 2], positions[b], positions[b + 1], positions[b + 2], positions[c], positions[c + 1], positions[c + 2]];
      const normalX = (by - ay) * (cz - az) - (bz - az) * (cy - ay);
      const normalY = (bz - az) * (cx - ax) - (bx - ax) * (cz - az);
      const normalZ = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
      if (normalZ === 0) continue; // edge-on to the columns: nothing passes through it
      const step = normalZ < 0 ? 1 : -1;
      const jFirst = Math.max(0, Math.ceil((Math.min(ay, by, cy) - oy) / voxel));
      const jLast = Math.min(ny - 1, Math.floor((Math.max(ay, by, cy) - oy) / voxel));
      for (let j = jFirst; j <= jLast; j++) {
        const y = oy + j * voxel;
        let from = Infinity;
        let to = -Infinity;
        for (const x of [crossRow(ax, ay, bx, by, y), crossRow(bx, by, cx, cy, y), crossRow(cx, cy, ax, ay, y)]) {
          if (x < from) from = x;
          if (x > to) to = x;
        }
        const iEnd = Math.min(nx, Math.ceil((to - ox) / voxel));
        for (let i = Math.max(0, Math.ceil((from - ox) / voxel)); i < iEnd; i++) {
          const x = ox + i * voxel;
          emit(i + nx * j, az - (normalX * (x - ax) + normalY * (y - ay)) / normalZ, step);
        }
      }
    }
  };

  const firstOfColumn = new Uint32Array(nx * ny + 1);
  eachCrossing((column) => firstOfColumn[column + 1]++);
  for (let column = 0; column < nx * ny; column++) firstOfColumn[column + 1] += firstOfColumn[column];
  const crossingZ = new Float64Array(firstOfColumn[nx * ny]);
  const crossingStep = new Int8Array(crossingZ.length);
  const filled = firstOfColumn.slice(0, nx * ny);
  eachCrossing((column, z, step) => {
    crossingZ[filled[column]] = z;
    crossingStep[filled[column]++] = step;
  });

  const inside = new Uint8Array(nx * ny * nz);
  for (let column = 0; column < nx * ny; column++) {
    const [first, end] = [firstOfColumn[column], firstOfColumn[column + 1]];
    // A column holds a handful of crossings: an insertion sort by z, in place.
    for (let m = first + 1; m < end; m++) {
      const [z, step] = [crossingZ[m], crossingStep[m]];
      let n = m - 1;
      for (; n >= first && crossingZ[n] > z; n--) {
        crossingZ[n + 1] = crossingZ[n];
        crossingStep[n + 1] = crossingStep[n];
      }
      crossingZ[n + 1] = z;
      crossingStep[n + 1] = step;
    }
    let winding = 0;
    let next = first;
    for (let k = 0; k < nz; k++) {
      const z = oz + k * voxel;
      while (next < end && crossingZ[next] < z) winding += crossingStep[next++];
      if (winding !== 0) inside[column + nx * ny * k] = 1;
    }
  }
  return inside;
}

/** The squared distance from p to the triangle a, b, c (Ericson, "Real-Time Collision Detection" 5.1.5). */
function squaredDistanceToTriangle(px: number, py: number, pz: number, ax: number, ay: number, az: number, bx: number, by: number, bz: number, cx: number, cy: number, cz: number): number {
  const [abx, aby, abz, acx, acy, acz, apx, apy, apz] = [bx - ax, by - ay, bz - az, cx - ax, cy - ay, cz - az, px - ax, py - ay, pz - az];
  const d1 = abx * apx + aby * apy + abz * apz;
  const d2 = acx * apx + acy * apy + acz * apz;
  // (v, w) are the closest point's coordinates along ab and ac.
  let v: number;
  let w: number;
  if (d1 <= 0 && d2 <= 0) [v, w] = [0, 0];
  else {
    const [bpx, bpy, bpz] = [px - bx, py - by, pz - bz];
    const d3 = abx * bpx + aby * bpy + abz * bpz;
    const d4 = acx * bpx + acy * bpy + acz * bpz;
    const [cpx, cpy, cpz] = [px - cx, py - cy, pz - cz];
    const d5 = abx * cpx + aby * cpy + abz * cpz;
    const d6 = acx * cpx + acy * cpy + acz * cpz;
    const vc = d1 * d4 - d3 * d2;
    const vb = d5 * d2 - d1 * d6;
    const va = d3 * d6 - d5 * d4;
    if (d3 >= 0 && d4 <= d3) [v, w] = [1, 0];
    else if (d6 >= 0 && d5 <= d6) [v, w] = [0, 1];
    else if (vc <= 0 && d1 >= 0 && d3 <= 0) [v, w] = [d1 / (d1 - d3), 0];
    else if (vb <= 0 && d2 >= 0 && d6 <= 0) [v, w] = [0, d2 / (d2 - d6)];
    else if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) {
      w = (d4 - d3) / (d4 - d3 + (d5 - d6));
      v = 1 - w;
    } else {
      v = vb / (va + vb + vc);
      w = vc / (va + vb + vc);
    }
  }
  const [dx, dy, dz] = [apx - v * abx - w * acx, apy - v * aby - w * acy, apz - v * abz - w * acz];
  return dx * dx + dy * dy + dz * dz;
}

/**
 * Input: a closed mesh (it may pass through itself) and the node spacing, in the mesh's unit. Output: the
 * signed distance to its surface at every node of a grid that holds the mesh with SDF_BAND_VOXELS + 1 nodes to
 * spare on each side, positive inside the UNION of everything the surface encloses. No side effects.
 * Memory: 5 bytes a node while it runs, 4 after.
 *
 * Trap: skin that lies inside the union (the thigh inside the belly) has distance 0 to itself but is inside,
 * so the field touches 0 there from above and never crosses it. Nodes exactly on such a sheet are lifted to a
 * hair above 0 for that reason.
 * shortcut: the distance is exact within SDF_BAND_VOXELS of the surface and clamped beyond. A sampler that blends
 * the eight nodes around a point reads a clamped node when the point is over 1 voxel from the surface, which
 * moves the level set by a small part of a voxel at most. Widen the band if a coupon shows it.
 */
export function voxeliseSolid(mesh: TriangleMesh, voxel: number): DistanceGrid {
  const { positions, indices } = mesh;
  const { min, max } = measureBounds(positions);
  const margin = SDF_BAND_VOXELS + 1;
  const origin: Vec3 = [min[0] - margin * voxel, min[1] - margin * voxel, min[2] - margin * voxel];
  const size = [0, 1, 2].map((axis) => Math.ceil((max[axis] - min[axis]) / voxel) + 2 * margin + 1) as [number, number, number];
  const [nx, ny, nz] = size;
  const inside = markInside(mesh, { origin, voxel, size });

  const band = SDF_BAND_VOXELS * voxel;
  const squared = new Float32Array(nx * ny * nz).fill(band * band);
  const firstNode = (low: number, axis: number) => Math.max(0, Math.ceil((low - band - origin[axis]) / voxel));
  const lastNode = (high: number, axis: number) => Math.min(size[axis] - 1, Math.floor((high + band - origin[axis]) / voxel));
  for (let t = 0; t < indices.length; t += 3) {
    const [a, b, c] = [indices[t] * 3, indices[t + 1] * 3, indices[t + 2] * 3];
    const [ax, ay, az, bx, by, bz, cx, cy, cz] = [positions[a], positions[a + 1], positions[a + 2], positions[b], positions[b + 1], positions[b + 2], positions[c], positions[c + 1], positions[c + 2]];
    const [i0, i1] = [firstNode(Math.min(ax, bx, cx), 0), lastNode(Math.max(ax, bx, cx), 0)];
    const [j0, j1] = [firstNode(Math.min(ay, by, cy), 1), lastNode(Math.max(ay, by, cy), 1)];
    const [k0, k1] = [firstNode(Math.min(az, bz, cz), 2), lastNode(Math.max(az, bz, cz), 2)];
    for (let k = k0; k <= k1; k++) {
      for (let j = j0; j <= j1; j++) {
        for (let i = i0; i <= i1; i++) {
          const node = i + nx * (j + ny * k);
          const d = squaredDistanceToTriangle(origin[0] + i * voxel, origin[1] + j * voxel, origin[2] + k * voxel, ax, ay, az, bx, by, bz, cx, cy, cz);
          if (d < squared[node]) squared[node] = d;
        }
      }
    }
  }

  const values = squared;
  const hair = voxel * 1e-3;
  for (let node = 0; node < values.length; node++) {
    const distance = Math.sqrt(values[node]);
    values[node] = inside[node] ? Math.max(distance, hair) : -distance;
  }
  return { origin, voxel, size, values };
}

/**
 * The grid's value at any point, blended from the eight nodes around it. A point outside the grid reads its
 * nearest face, which is outside the solid by construction (the margin).
 */
export function sampleDistance({ origin, voxel, size, values }: DistanceGrid, x: number, y: number, z: number): number {
  const [nx, ny] = size;
  const gx = Math.min(Math.max((x - origin[0]) / voxel, 0), size[0] - 1.000001);
  const gy = Math.min(Math.max((y - origin[1]) / voxel, 0), size[1] - 1.000001);
  const gz = Math.min(Math.max((z - origin[2]) / voxel, 0), size[2] - 1.000001);
  const [i, j, k] = [Math.floor(gx), Math.floor(gy), Math.floor(gz)];
  const [fx, fy, fz] = [gx - i, gy - j, gz - k];
  const node = i + nx * (j + ny * k);
  const below = (values[node] * (1 - fx) + values[node + 1] * fx) * (1 - fy) + (values[node + nx] * (1 - fx) + values[node + nx + 1] * fx) * fy;
  const above = (values[node + nx * ny] * (1 - fx) + values[node + nx * ny + 1] * fx) * (1 - fy) + (values[node + nx * ny + nx] * (1 - fx) + values[node + nx * ny + nx + 1] * fx) * fy;
  return below * (1 - fz) + above * fz;
}
