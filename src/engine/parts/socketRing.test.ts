import { expect, test } from 'vitest';
import { makeBox } from '../export/testMeshes';
import { joinMeshes } from '../export/triangleMesh';
import { readStl } from '../export/readStl';
import { validateGeometry } from '../export/validateGeometry';
import { writeStl } from '../export/writeStl';
import { cutOwnSkin } from './cutOwnSkin';
import { findOpenRims, matchRing, seatRing } from './socketRing';

// The body: a unit box whose top face is the socket patch. The part: a box on top of it, its bottom face open,
// its four root vertices a little off the body's corners (a subdivided part never lands exactly on the ring).
const body = makeBox([0, 0, 0], [1, 1, 1]);
const socket = Uint8Array.from({ length: 8 }, (_, v) => (body.positions[v * 3 + 2] === 1 ? 1 : 0));
const makeOpenPart = () => {
  const box = makeBox([0.02, -0.01, 1.01], [1.01, 0.98, 2]);
  const bottom = (v: number) => box.positions[v * 3 + 2] < 1.5;
  const indices = Uint32Array.from(Array.from({ length: box.indices.length / 3 }, (_, t) => t).filter((t) => ![0, 1, 2].every((c) => bottom(box.indices[t * 3 + c]))).flatMap((t) => [...box.indices.subarray(t * 3, t * 3 + 3)]));
  return { positions: box.positions, indices };
};

test('findOpenRims: a closed box has no rim; a box with its bottom open has one of four', () => {
  expect(findOpenRims(body.indices)).toEqual([]);
  const rims = findOpenRims(makeOpenPart().indices);
  expect(rims).toHaveLength(1);
  expect([...rims[0]].sort()).toEqual([0, 1, 2, 3]);
});

test('matchRing pairs each body ring vertex with the part vertex nearest it, and refuses a ring of another count', () => {
  const part = makeOpenPart();
  const rim = cutOwnSkin(body.indices, socket).loops[0];
  const pairs = matchRing(rim, body.positions, findOpenRims(part.indices)[0], part.positions)!;
  for (const [b, p] of pairs) {
    const gap = Math.hypot(...[0, 1, 2].map((axis) => body.positions[b * 3 + axis] - part.positions[p * 3 + axis]));
    expect(gap).toBeLessThan(0.05);
  }
  expect(matchRing(rim, body.positions, [0, 1, 2], part.positions)).toBeNull();
});

test('a seated part and the cut body are one closed solid once the STL welds them: no cap, no union', () => {
  const part = makeOpenPart();
  const cut = cutOwnSkin(body.indices, socket);
  seatRing(part.positions, matchRing(cut.loops[0], body.positions, findOpenRims(part.indices)[0], part.positions)!, body.positions);
  const joined = joinMeshes({ positions: body.positions, indices: cut.indices }, part);
  const report = validateGeometry(readStl(writeStl(joined)));
  expect(report.boundaryEdges).toBe(0);
  expect(report.misorientedEdges).toBe(0);
  expect(report.partCount).toBe(1);
  expect(report.signedVolume).toBeGreaterThan(1.9);
});
