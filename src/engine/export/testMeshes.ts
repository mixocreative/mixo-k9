// Tiny solids for the export tests: a box, several meshes joined into one, and the Gate A P0 cube at print size.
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

/** The P0 fixture: a 0.1 m cube, exported in millimetres at 1:oneTo. */
export function exportCubeAt(oneTo: number): TriangleMesh {
  // Off the origin and not a power of two, so float32 rounding is really in play.
  const cubeM = makeBox([0.013, -0.05, 0.2], [0.113, 0.05, 0.3]);
  return scaleToPrintMm(cubeM, resolvePrintScale({ kind: 'ratio', oneTo }, measureBounds(cubeM.positions)));
}
