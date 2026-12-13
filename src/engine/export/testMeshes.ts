// Tiny solids for the export tests: a box, several meshes joined into one, a tube folded through itself, and
// the Gate A P0 cube at print size.
// Imported only by *.test.ts files.
import { resolvePrintScale, scaleToPrintMm } from './scale';
import { measureBounds, type TriangleMesh, type Vec3 } from './triangleMesh';

// Two triangles per face, each wound anticlockwise seen from outside (outward normals).
const BOX_TRIANGLES = [
  0, 2, 1, 0, 3, 2, // z = min
  4, 5, 6, 4, 6, 7, // z = max
  0, 1, 5, 0, 5, 4, // y = min
  3, 7, 6, 3, 6, 2, // y = max
  0, 4, 7, 0, 7, 3, // x = min
  1, 2, 6, 1, 6, 5, // x = max
];

/** An axis-aligned box: 8 vertices, 12 triangles; the last two triangles are the x = max face. */
export function makeBox(min: Vec3, max: Vec3): TriangleMesh {
  const [x0, y0, z0] = min;
  const [x1, y1, z1] = max;
  return {
    positions: new Float32Array([
      x0, y0, z0, x1, y0, z0, x1, y1, z0, x0, y1, z0,
      x0, y0, z1, x1, y0, z1, x1, y1, z1, x0, y1, z1,
    ]),
    indices: new Uint32Array(BOX_TRIANGLES),
  };
}

/** One mesh holding every input as a separate part; no vertices are merged. */
export function joinMeshes(...meshes: TriangleMesh[]): TriangleMesh {
  const positions: number[] = [];
  const indices: number[] = [];
  for (const mesh of meshes) {
    const firstVertex = positions.length / 3;
    positions.push(...mesh.positions);
    for (const index of mesh.indices) indices.push(index + firstVertex);
  }
  return { positions: new Float32Array(positions), indices: new Uint32Array(indices) };
}

// The folded tube's path in the y-z plane: where each ring's centre is, and how far the tube has turned (degrees
// about X) when it gets there. Trap: no ring shares a corner or a line with the next, or the fixture itself
// would have flat triangles and fail before the fold is tested.
const FOLD_RINGS: [y: number, z: number, turnDeg: number][] = [
  [0, 0.5, 0], [3, 0.5, 0], // the body: straight up
  [3.6, 1.5, 90], [3, 2.6, 180], [2.5, 2.6, 180], // over the top and back down, clear of the body
  [1.9, 2, 270], [1.9, -1, 270], // the limb: straight back through the body and out the far side
];
/** How much of the folded tube is inside two skins at once, for a tube of side 1: the limb's pass through the body. */
export const FOLD_OVERLAP_VOLUME = 1;

/**
 * The "sitting" fixture: ONE closed tube of square section (`side` across), bent round so its end passes
 * straight through its start, as a thigh is pushed through a belly. One part, no holes, wound outward, and
 * cutting itself. Its signed volume counts the overlap twice: the union is that less FOLD_OVERLAP_VOLUME × side³.
 */
export function makeFoldedTube(side: number): TriangleMesh {
  const positions: number[] = [];
  for (const [y, z, turnDeg] of FOLD_RINGS) {
    const turn = (turnDeg * Math.PI) / 180;
    // Across the tube, at right angles to the way it is heading.
    const [acrossY, acrossZ] = [-Math.sin(turn) / 2, Math.cos(turn) / 2];
    for (const [x, end] of [[0, -1], [1, -1], [1, 1], [0, 1]]) positions.push(x * side, (y + end * acrossY) * side, (z + end * acrossZ) * side);
  }
  const last = (FOLD_RINGS.length - 1) * 4;
  const indices = [0, 1, 2, 0, 2, 3, last, last + 2, last + 1, last, last + 3, last + 2]; // the two end caps
  for (let ring = 0; ring < last; ring += 4) {
    for (let corner = 0; corner < 4; corner++) {
      const [a, b] = [ring + corner, ring + ((corner + 1) % 4)];
      indices.push(a, a + 4, b + 4, a, b + 4, b);
    }
  }
  return { positions: new Float32Array(positions), indices: new Uint32Array(indices) };
}

/** The P0 fixture: a 0.1 m cube, exported in millimetres at 1:oneTo. */
export function exportCubeAt(oneTo: number): TriangleMesh {
  // Off the origin and not a power of two, so float32 rounding is really in play.
  const cubeM = makeBox([0.013, -0.05, 0.2], [0.113, 0.05, 0.3]);
  return scaleToPrintMm(cubeM, resolvePrintScale({ kind: 'ratio', oneTo }, measureBounds(cubeM.positions)));
}
