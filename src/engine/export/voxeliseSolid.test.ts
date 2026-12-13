import { expect, test } from 'vitest';
import { SDF_BAND_VOXELS } from '../limits';
import { joinMeshes, makeBox } from './testMeshes';
import { sampleDistance, voxeliseSolid } from './voxeliseSolid';

test('where two solids overlap the grid is inside, not hollow: a union, never parity', () => {
  const grid = voxeliseSolid(joinMeshes(makeBox([0, 0, 0], [10, 10, 10]), makeBox([5, 5, 5], [15, 15, 15])), 0.37);
  expect(sampleDistance(grid, 7.5, 7.5, 7.5)).toBeGreaterThan(0); // inside both: parity would say outside
  expect(sampleDistance(grid, 2, 2, 2)).toBeGreaterThan(0); // inside one
  expect(sampleDistance(grid, 13, 13, 13)).toBeGreaterThan(0); // inside the other
  expect(sampleDistance(grid, 13, 13, 2)).toBeLessThan(0); // inside the bounds, outside both
  expect(sampleDistance(grid, -50, 0, 0)).toBeLessThan(0); // off the grid
});

test('the value is the distance to the surface, positive inside, clamped past the band', () => {
  const voxel = 0.37;
  const grid = voxeliseSolid(makeBox([0, 0, 0], [10, 10, 10]), voxel);
  expect(sampleDistance(grid, 0.2, 5, 5)).toBeCloseTo(0.2, 3);
  expect(sampleDistance(grid, 5, -0.3, 5)).toBeCloseTo(-0.3, 3);
  expect(sampleDistance(grid, 5, 5, 5)).toBeCloseTo(SDF_BAND_VOXELS * voxel, 5);
});

test('a column that runs exactly along shared edges and through corners neither leaks nor doubles', () => {
  // Voxel 1 and whole-number corners: every node column lies on a face, an edge, a diagonal or a corner.
  const grid = voxeliseSolid(makeBox([0, 0, 0], [4, 4, 4]), 1);
  // Half-open on every axis: four nodes a side, so exactly the box's volume. A leak fills a column to the top.
  expect(grid.values.filter((value) => value > 0).length).toBe(64);
});
