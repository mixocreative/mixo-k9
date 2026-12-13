import { expect, test } from 'vitest';
import { checkManifoldStatus } from './checkManifoldStatus';
import { exportCubeAt } from './testMeshes';
import { validateGeometry } from './validateGeometry';

test('Manifold agrees with validateGeometry on what is a closed, oriented surface', async () => {
  const cube = exportCubeAt(1);
  const open = { positions: cube.positions, indices: cube.indices.slice(0, 30) };
  const flipped = { positions: cube.positions, indices: cube.indices.slice() };
  [flipped.indices[1], flipped.indices[2]] = [flipped.indices[2], flipped.indices[1]];

  expect(await checkManifoldStatus(cube)).toBe('NoError');
  expect(await checkManifoldStatus(open)).toBe('NotManifold');
  expect(await checkManifoldStatus(flipped)).toBe('NotManifold');
  expect(validateGeometry(open).boundaryEdges).toBeGreaterThan(0);
  expect(validateGeometry(flipped).misorientedEdges).toBeGreaterThan(0);
});
