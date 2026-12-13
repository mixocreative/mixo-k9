// topologyRevision's byte recipe (spec §08): vertex count then indices, uint32 little-endian, per primitive.
import { createHash } from 'node:crypto';
import { expect, test } from 'vitest';
import { hashTopology } from '../../tools/k9/hashTopology';

const sha256 = (bytes: number[]) => createHash('sha256').update(Uint8Array.from(bytes)).digest('hex');

test('one triangle hashes to the bytes written out by hand', () => {
  // 3 vertices, then indices 0 1 2, each as four little-endian bytes.
  expect(hashTopology([{ vertexCount: 3, indices: [0, 1, 2] }])).toBe(sha256([3, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 2, 0, 0, 0]));
});

test('the width glTF stored the indices in does not change the hash', () => {
  const indices = [0, 1, 2, 2, 1, 3];
  expect(hashTopology([{ vertexCount: 4, indices: Uint16Array.from(indices) }]))
    .toBe(hashTopology([{ vertexCount: 4, indices: Uint32Array.from(indices) }]));
});

test('vertex count, winding and primitive order all change the hash', () => {
  const quad = { vertexCount: 4, indices: [0, 1, 2, 2, 1, 3] };
  const tri = { vertexCount: 3, indices: [0, 1, 2] };
  const base = hashTopology([quad, tri]);
  expect(hashTopology([{ ...quad, vertexCount: 5 }, tri])).not.toBe(base);
  expect(hashTopology([{ ...quad, indices: [0, 2, 1, 2, 1, 3] }, tri])).not.toBe(base);
  expect(hashTopology([tri, quad])).not.toBe(base);
});
