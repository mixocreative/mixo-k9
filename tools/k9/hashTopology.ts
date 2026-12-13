// k9 package: topologyRevision, the hash that says whether the detail mesh's triangles changed (spec §08).
import { createHash } from 'node:crypto';

/** One glTF mesh primitive, reduced to what the hash reads. */
export interface PrimitiveTopology {
  vertexCount: number;
  indices: ArrayLike<number>;
}

/**
 * Input: every mesh primitive of the detail GLB, in glTF order. Output: the sha256 hex of, for each primitive,
 * its vertex count then its index buffer, all as uint32 little-endian. No side effects.
 * Trap: glTF stores indices as uint8, uint16 or uint32, whichever fits, so hashing the file's own bytes would
 * change the revision when a mesh merely crosses 65 535 vertices' worth of storage. Always widen to uint32.
 */
export function hashTopology(primitives: PrimitiveTopology[]): string {
  const hash = createHash('sha256');
  for (const { vertexCount, indices } of primitives) {
    const bytes = Buffer.alloc(4 + 4 * indices.length);
    bytes.writeUInt32LE(vertexCount, 0);
    for (let i = 0; i < indices.length; i++) bytes.writeUInt32LE(indices[i], 4 + 4 * i);
    hash.update(bytes);
  }
  return hash.digest('hex');
}
