// The resolve of spec §07 "Posed self-intersection" (DECISIONS D-SELF-2): rebuilds a mesh that passes through
// itself as ONE solid, the union of everything its surface encloses. voxeliseSolid samples that volume; Manifold's
// levelSet draws a surface round it. Used only when the solid checks say the posed dog needs it.
import { RESOLVE_CLEAR_SEEK_VOXELS, RESOLVE_CRUMB_FRACTION, RESOLVE_NUDGE_VOXELS, RESOLVE_WELD_VOXELS, SDF_BAND_VOXELS } from '../limits';
import { loadManifold } from './loadManifold';
import { cross, dot, measureBounds, readVertex, type Bounds, type TriangleMesh } from './triangleMesh';
import { sampleDistance, voxeliseSolid } from './voxeliseSolid';

export interface RebuiltSolid {
  meshMm: TriangleMesh;
  /** The grid spacing the solid was rebuilt at: the smallest detail that survives. */
  voxelMm: number;
  /** Vertices that came out on the same point as another and were pulled apart (separateTouchingSheets). */
  touchingVertices: number;
}

/**
 * The finest grid spacing whose grid over these bounds stays within maxVoxels nodes. Input: bounds in mm.
 * Trap: the grid is wider than the bounds by voxeliseSolid's margin, so the cube root of volume over budget
 * is only the first guess; a flat or thin dog would overshoot it. Stepped up until the real count fits.
 */
export function chooseVoxelMm({ min, max }: Bounds, maxVoxels: number): number {
  const extent = [max[0] - min[0], max[1] - min[1], max[2] - min[2]];
  const nodes = (voxel: number) => extent.reduce((count, side) => count * (Math.ceil(side / voxel) + 2 * (SDF_BAND_VOXELS + 1) + 1), 1);
  let voxelMm = Math.cbrt((extent[0] * extent[1] * extent[2]) / maxVoxels);
  while (nodes(voxelMm) > maxVoxels) voxelMm *= 1.02;
  return voxelMm;
}

/**
 * The triangles of the largest closed shell and of every other shell at least crumbFraction of its volume.
 * Output: a new index list; the positions are untouched (vertices of dropped shells stay, unused).
 * Drops two things. Sealed air pockets (between thigh and belly, behind a bent knee): a pocket is a shell
 * wound inwards, its volume is negative, and the solid checks would count it as a second part; without it the
 * pocket prints filled. And crumbs: a wall or a neck thinner than a voxel comes out of the grid as loose specks.
 * Trap: anything larger is kept, so a real second part (a tail the grid cut off) still fails SOLID-PARTS.
 */
function keepSolidShells({ positions, indices }: TriangleMesh, crumbFraction: number): Uint32Array {
  const parent = Uint32Array.from({ length: positions.length / 3 }, (_, vertex) => vertex);
  const findRoot = (vertex: number): number => {
    while (parent[vertex] !== vertex) vertex = parent[vertex] = parent[parent[vertex]];
    return vertex;
  };
  for (let t = 0; t < indices.length; t += 3) {
    parent[findRoot(indices[t + 1])] = findRoot(indices[t]);
    parent[findRoot(indices[t + 2])] = findRoot(indices[t]);
  }
  const sixVolumes = new Float64Array(parent.length);
  for (let t = 0; t < indices.length; t += 3) {
    const [a, b, c] = [readVertex(positions, indices[t]), readVertex(positions, indices[t + 1]), readVertex(positions, indices[t + 2])];
    sixVolumes[findRoot(indices[t])] += dot(a, cross(b, c));
  }
  const smallest = sixVolumes.reduce((most, volume) => Math.max(most, volume), 0) * crumbFraction;
  return indices.filter((_, corner) => sixVolumes[findRoot(indices[corner])] >= smallest);
}

/**
 * Pulls apart vertices that sit on exactly the same point. Changes `positions` in place; returns how many moved.
 * Why: where a wall or a gap is thinner than a voxel, levelSet lets two sheets of the surface meet at a point
 * and gives each sheet its own vertex there. That is a manifold to Manifold, but an STL has no vertices, only
 * positions: read back, the two become one and the edges round it get four faces (SOLID-EDGE).
 * How: each vertex is pulled towards the middle of its own neighbours, less the pull the vertices at that
 * point share. Trap: the shared part must come off. Two sheets nested like one cone in another are both
 * pulled the same way, and moved by the same step they stay together and cut each other.
 * Trap: a nudge, not a proof. Sheets with the same neighbours' middle stay put and the re-check fails the file,
 * and a nudge can push one sheet through its neighbour. So a rebuild that fails its check is made again with
 * `clearVoxels`, which leaves this a handful of points a dog instead of hundreds.
 */
function separateTouchingSheets({ positions, indices }: TriangleMesh, nudge: number): number {
  const vertexCount = positions.length / 3;
  const order = Uint32Array.from({ length: vertexCount }, (_, vertex) => vertex).sort(
    (u, v) => positions[u * 3] - positions[v * 3] || positions[u * 3 + 1] - positions[v * 3 + 1] || positions[u * 3 + 2] - positions[v * 3 + 2],
  );
  const samePoint = (u: number, v: number) => positions[u * 3] === positions[v * 3] && positions[u * 3 + 1] === positions[v * 3 + 1] && positions[u * 3 + 2] === positions[v * 3 + 2];
  const touching = new Uint8Array(vertexCount);
  for (let n = 1; n < vertexCount; n++) if (samePoint(order[n - 1], order[n])) touching[order[n - 1]] = touching[order[n]] = 1;

  // The sum of each touching vertex's neighbours (each counted twice, once per triangle either side of the edge).
  const sum = new Float64Array(vertexCount * 3);
  const count = new Uint32Array(vertexCount);
  for (let t = 0; t < indices.length; t += 3) {
    for (let corner = 0; corner < 3; corner++) {
      const vertex = indices[t + corner];
      if (!touching[vertex]) continue;
      for (const other of [indices[t + ((corner + 1) % 3)], indices[t + ((corner + 2) % 3)]]) {
        for (let axis = 0; axis < 3; axis++) sum[vertex * 3 + axis] += positions[other * 3 + axis];
        count[vertex]++;
      }
    }
  }
  // Vertices on one point are neighbours in `order`: walk each run of them.
  for (let first = 0; first < vertexCount; first++) {
    if (!touching[order[first]]) continue;
    let end = first + 1;
    while (end < vertexCount && samePoint(order[first], order[end])) end++;
    const run = Array.from(order.subarray(first, end)).filter((vertex) => count[vertex] > 0);
    const middles = run.map((vertex) => [0, 1, 2].map((axis) => sum[vertex * 3 + axis] / count[vertex]));
    const shared = [0, 1, 2].map((axis) => middles.reduce((total, middle) => total + middle[axis], 0) / run.length);
    run.forEach((vertex, n) => {
      const pull = middles[n].map((value, axis) => value - shared[axis]);
      const length = Math.hypot(...pull);
      if (length > 0) for (let axis = 0; axis < 3; axis++) positions[vertex * 3 + axis] += (pull[axis] / length) * nudge;
    });
    first = end - 1;
  }
  return touching.reduce((moved, flag) => moved + flag, 0);
}

/**
 * Input: a closed mesh in millimetres that may pass through itself, the most grid nodes this device may
 * spend, and how far from the surface the field is kept (in voxels; 0 on a first try, RESOLVE_CLEAR_VOXELS on a
 * retry). Output: one manifold solid with the union's volume, and the spacing it was built at.
 * Side effects: loads the Manifold WASM on first use.
 *
 * Loses: detail finer than the voxel, the original vertices (so UVs and vertex colour: a full-colour export
 * is shape only after this), sealed air pockets, which are filled, and crumbs of walls thinner than the voxel.
 * Trap: the result is not promised Printable. Manifold promises a manifold; the pipeline re-imports and
 * re-checks it like any other file (D-LABEL-1), and a part the grid broke off still fails SOLID-PARTS.
 */
export async function resolveSelfIntersection(meshMm: TriangleMesh, maxVoxels: number, clearVoxels = 0): Promise<RebuiltSolid> {
  const bounds = measureBounds(meshMm.positions);
  const voxelMm = chooseVoxelMm(bounds, maxVoxels);
  const grid = voxeliseSolid(meshMm, voxelMm);
  const wasm = await loadManifold();
  // One voxel of room: the surface must close inside the box, or levelSet caps it flat at the wall.
  const box = { min: bounds.min.map((low) => low - voxelMm), max: bounds.max.map((high) => high + voxelMm) } as { min: [number, number, number]; max: [number, number, number] };
  // Trap: levelSet moves a sample that is close to the surface ONTO the surface and joins every crossing round
  // it into that one point (it saves triangles: half of them). Where thigh lies on belly the gap is thinner than
  // a voxel somewhere along the whole line of contact, so two sheets get joined at a point, hundreds of times a
  // dog. separateTouchingSheets then has to pull each pair apart, and a nudge is no proof: on some dogs it
  // pushed one sheet through the other on every grid (SOLID-SELFINT, a Pug howling, 2026-12-14). With
  // clearVoxels a sample is read from further off, levelSet leaves it where it is, and the sheets come out apart.
  const clear = clearVoxels * voxelMm;
  const readField = ([x, y, z]: readonly number[]) => {
    const distance = sampleDistance(grid, x, y, z);
    return Math.abs(distance) < clear ? (distance > 0 ? clear : -clear) : distance;
  };
  // The fourth argument is the level (0: the surface itself); the fifth makes levelSet seek the surface, -1 not.
  const raw = wasm.Manifold.levelSet(readField, box, voxelMm, 0, clear > 0 ? RESOLVE_CLEAR_SEEK_VOXELS * voxelMm : -1);
  // Marching a grid leaves zero-length edges wherever the surface grazes a node; welding them away is what
  // clears SOLID-DEGENERATE. Trap: keep the tolerance tiny. A larger one thins the triangle count nicely and
  // pushes one sheet through another wherever two are close (measured: 0.01 of a voxel already cuts).
  const solid = raw.simplify(RESOLVE_WELD_VOXELS * voxelMm);
  const mesh = solid.getMesh();
  const positions = Float32Array.from(mesh.vertProperties);
  const rebuilt = { positions, indices: keepSolidShells({ positions, indices: mesh.triVerts }, RESOLVE_CRUMB_FRACTION) };
  raw.delete();
  solid.delete();
  const touchingVertices = separateTouchingSheets(rebuilt, RESOLVE_NUDGE_VOXELS * voxelMm);
  return { meshMm: rebuilt, voxelMm, touchingVertices };
}
