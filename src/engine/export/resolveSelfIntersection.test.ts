import { expect, test } from 'vitest';
import { RESOLVE_CLEAR_VOXELS, SDF_BAND_VOXELS } from '../limits';
import { decideExportLabel } from './decideExportLabel';
import { readStl } from './readStl';
import { chooseVoxelMm, resolveSelfIntersection } from './resolveSelfIntersection';
import { FOLD_OVERLAP_VOLUME, joinMeshes, makeBox, makeFoldedTube } from './testMeshes';
import { measureBounds, type TriangleMesh } from './triangleMesh';
import { validateGeometry } from './validateGeometry';
import { writeStl } from './writeStl';

// Small enough to run in well under a second; the dog's budgets are in limits.ts.
const MAX_VOXELS = 200_000;
// How far the rebuilt volume may be from the true union: the grid rounds every sharp edge off.
const VOLUME_TOL = 0.01;
const checkAsFile = (meshMm: TriangleMesh) => validateGeometry(readStl(writeStl(meshMm)));

test('two overlapping cubes become one closed solid with the volume of their union', async () => {
  const cubes = joinMeshes(makeBox([0, 0, 0], [10, 10, 10]), makeBox([5, 5, 5], [15, 15, 15]));
  expect(decideExportLabel(checkAsFile(cubes)).failing).toEqual(['SOLID-SELFINT', 'SOLID-PARTS']);

  const report = checkAsFile((await resolveSelfIntersection(cubes, MAX_VOXELS)).meshMm);
  expect(decideExportLabel(report).failing).toEqual([]);
  const union = 1000 + 1000 - 125;
  expect(Math.abs(report.signedVolume - union)).toBeLessThan(union * VOLUME_TOL);
});

test('a tube folded through itself becomes one solid: the overlap is counted once', async () => {
  const side = 10;
  const folded = checkAsFile(makeFoldedTube(side));
  // The fixture is what a sitting dog is: one whole, outward surface whose only fault is cutting itself.
  expect(decideExportLabel(folded).failing).toEqual(['SOLID-SELFINT']);

  const { meshMm, voxelMm } = await resolveSelfIntersection(makeFoldedTube(side), MAX_VOXELS);
  const report = checkAsFile(meshMm);
  expect(decideExportLabel(report).failing).toEqual([]);
  const union = folded.signedVolume - FOLD_OVERLAP_VOLUME * side ** 3;
  expect(Math.abs(report.signedVolume - union)).toBeLessThan(union * VOLUME_TOL);
  // The solid keeps the size it had, to within the voxel it was rebuilt at.
  for (let axis = 0; axis < 3; axis++) expect(Math.abs(report.bounds.max[axis] - folded.bounds.max[axis])).toBeLessThan(voxelMm);
});

test('two solids a hair apart: a cleared field brings their surfaces out apart, with nothing to nudge', async () => {
  // A block resting on a block along one edge, the gap opening from nothing to a few voxels: what a thigh on a
  // belly is. Uncleared, levelSet joins the two surfaces at points all along the gap (158 when this was written).
  const upper = makeBox([0, 10, 0], [10, 20, 10]);
  [[0, 9.8], [1, 11.5], [5, 11.9], [4, 10.1]].forEach(([vertex, y]) => (upper.positions[vertex * 3 + 1] = y));
  const resting = joinMeshes(makeBox([0, 0, 0], [10, 10, 10]), upper);

  expect((await resolveSelfIntersection(resting, MAX_VOXELS)).touchingVertices).toBeGreaterThan(50);
  const { meshMm, touchingVertices } = await resolveSelfIntersection(resting, MAX_VOXELS, RESOLVE_CLEAR_VOXELS);
  expect(touchingVertices).toBe(0);
  expect(decideExportLabel(checkAsFile(meshMm)).failing).toEqual([]);
});

test('the voxel is the finest that keeps the whole grid, margin included, within the budget', () => {
  const nodes = (extent: number[], voxel: number) => extent.reduce((count, side) => count * (Math.ceil(side / voxel) + 2 * (SDF_BAND_VOXELS + 1) + 1), 1);
  // A flat slab: the margin is most of its thin side, the case the cube root alone gets wrong.
  for (const extent of [[100, 100, 100], [200, 2, 150], [35, 100, 123]]) {
    const voxel = chooseVoxelMm(measureBounds(new Float32Array([0, 0, 0, ...extent])), MAX_VOXELS);
    expect(nodes(extent, voxel)).toBeLessThanOrEqual(MAX_VOXELS);
    expect(nodes(extent, voxel / 1.1)).toBeGreaterThan(MAX_VOXELS);
  }
  // Twice the dog at the same budget is twice the voxel: detail is a share of the dog, not a size in millimetres.
  expect(chooseVoxelMm({ min: [0, 0, 0], max: [70, 200, 246] }, MAX_VOXELS)).toBeCloseTo(2 * chooseVoxelMm({ min: [0, 0, 0], max: [35, 100, 123] }, MAX_VOXELS), 1);
});
