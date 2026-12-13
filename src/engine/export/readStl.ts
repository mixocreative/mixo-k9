// Reads a binary STL back into an indexed mesh, for the re-import check of spec §07 step 9.
import { STL_HEADER_BYTES, STL_TRIANGLE_BYTES } from './writeStl';
import type { TriangleMesh } from './triangleMesh';

/**
 * Input: the bytes of a binary STL. Output: the mesh, in the file's unit, with corners at the same position
 * welded into one vertex. Pure. Throws RangeError if the size does not match the triangle count (a truncated
 * file, or an ASCII STL, which this does not read).
 * Trap: corners weld only when their three float32 values are identical. That is exact for a file writeStl made;
 * a file from another tool with almost-equal corners reads as full of holes, which is the truth about that file.
 * shortcut: the weld keys are strings, about a second per million corners; pack the float bits into numbers if
 * the P2/P5 export budgets (BUILD-PLAN) say re-import is too slow.
 */
export function readStl(buffer: ArrayBuffer): TriangleMesh {
  const view = new DataView(buffer);
  const triangleCount = buffer.byteLength >= STL_HEADER_BYTES + 4 ? view.getUint32(STL_HEADER_BYTES, true) : -1;
  if (buffer.byteLength !== STL_HEADER_BYTES + 4 + triangleCount * STL_TRIANGLE_BYTES) {
    throw new RangeError(`readStl: ${buffer.byteLength} bytes is not a binary STL of ${triangleCount} triangles.`);
  }

  const positions: number[] = [];
  const indices = new Uint32Array(triangleCount * 3);
  const vertexAt = new Map<string, number>();
  for (let corner = 0; corner < triangleCount * 3; corner++) {
    // Skip the header, the count, each triangle's normal, and the attribute bytes of the triangles before.
    const offset = STL_HEADER_BYTES + 4 + Math.floor(corner / 3) * STL_TRIANGLE_BYTES + 12 + (corner % 3) * 12;
    const xyz = [view.getFloat32(offset, true), view.getFloat32(offset + 4, true), view.getFloat32(offset + 8, true)];
    const key = xyz.join(',');
    let vertex = vertexAt.get(key);
    if (vertex === undefined) {
      vertex = positions.length / 3;
      vertexAt.set(key, vertex);
      positions.push(...xyz);
    }
    indices[corner] = vertex;
  }
  return { positions: new Float32Array(positions), indices };
}
