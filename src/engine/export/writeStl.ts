// Writes a mesh as binary STL. STL has no unit field; millimetres is the convention every slicer assumes.
import { cross, readVertex, subtract, type TriangleMesh } from './triangleMesh';

export const STL_HEADER_BYTES = 80;
export const STL_TRIANGLE_BYTES = 50; // normal + three corners as float32, then a 2-byte attribute count

// Trap: a header that starts with the word "solid" makes some readers take the file for ASCII STL.
const HEADER_TEXT = 'mixoK9 binary STL, millimetres';

/**
 * Input: a mesh already in millimetres (scaleToPrintMm). Output: the file's bytes. Pure.
 * Trap: STL stores each triangle's corners again, so the shared vertices are gone from the file; readStl welds
 * them back by exact position.
 */
export function writeStl(meshMm: TriangleMesh): ArrayBuffer {
  const { positions, indices } = meshMm;
  const triangleCount = indices.length / 3;
  const buffer = new ArrayBuffer(STL_HEADER_BYTES + 4 + triangleCount * STL_TRIANGLE_BYTES);
  new Uint8Array(buffer).set(new TextEncoder().encode(HEADER_TEXT));
  const view = new DataView(buffer);
  view.setUint32(STL_HEADER_BYTES, triangleCount, true);

  let offset = STL_HEADER_BYTES + 4;
  for (let triangle = 0; triangle < triangleCount; triangle++) {
    const corners = [0, 1, 2].map((corner) => readVertex(positions, indices[triangle * 3 + corner]));
    const normal = cross(subtract(corners[1], corners[0]), subtract(corners[2], corners[0]));
    const length = Math.hypot(...normal) || 1; // a degenerate triangle keeps the zero normal
    for (const value of [...normal.map((n) => n / length), ...corners.flat()]) {
      view.setFloat32(offset, value, true);
      offset += 4;
    }
    offset += 2;
  }
  return buffer;
}
