import { expect, test } from 'vitest';
import { countSelfIntersections } from './countSelfIntersections';
import { decideExportLabel } from './decideExportLabel';
import { joinMeshes, makeBox } from './testMeshes';
import type { TriangleMesh } from './triangleMesh';
import { validateGeometry } from './validateGeometry';

const unitCube = (): TriangleMesh => makeBox([0, 0, 0], [1, 1, 1]);
const failing = (mesh: TriangleMesh, intendedParts = 1) => decideExportLabel(validateGeometry(mesh, intendedParts)).failing;

test('a unit cube is Printable', () => {
  const report = validateGeometry(unitCube());
  expect(report).toMatchObject({ triangleCount: 12, partCount: 1, boundaryEdges: 0, bounds: { min: [0, 0, 0], max: [1, 1, 1] } });
  expect(report.signedVolume).toBeCloseTo(1);
  expect(decideExportLabel(report)).toEqual({ label: 'printable', failing: [], warnings: [] });
});

test('a cube with a missing face is Failed: four boundary edges', () => {
  const cube = unitCube();
  const open = { positions: cube.positions, indices: cube.indices.slice(0, 30) };
  expect(validateGeometry(open).boundaryEdges).toBe(4);
  expect(failing(open)).toContain('SOLID-OPEN');
});

test('two separate cubes fail the part count when one part is intended, and pass when two are', () => {
  const two = joinMeshes(unitCube(), makeBox([3, 0, 0], [4, 1, 1]));
  expect(failing(two)).toEqual(['SOLID-PARTS']);
  expect(failing(two, 2)).toEqual([]);
});

test('one flipped triangle fails winding, on its three edges', () => {
  const cube = unitCube();
  [cube.indices[1], cube.indices[2]] = [cube.indices[2], cube.indices[1]];
  expect(validateGeometry(cube).misorientedEdges).toBe(3);
  expect(failing(cube)).toEqual(['SOLID-WINDING']);
});

test('a cube wound inside out fails volume only', () => {
  const cube = unitCube();
  for (let i = 0; i < cube.indices.length; i += 3) {
    [cube.indices[i + 1], cube.indices[i + 2]] = [cube.indices[i + 2], cube.indices[i + 1]];
  }
  expect(failing(cube)).toEqual(['SOLID-VOLUME']);
});

test('an edge shared by four faces fails the edge check', () => {
  // Two cubes that meet along one edge, with that edge's two vertices shared.
  const two = joinMeshes(unitCube(), makeBox([1, 1, 0], [2, 2, 1]));
  two.indices = two.indices.map((index) => (index === 8 ? 2 : index === 12 ? 6 : index));
  expect(validateGeometry(two).overSharedEdges).toBe(1);
  expect(failing(two)).toEqual(['SOLID-EDGE']);
});

test('a NaN coordinate and a collapsed triangle are each reported', () => {
  const nan = unitCube();
  nan.positions[0] = NaN;
  expect(failing(nan)).toContain('SOLID-NONFINITE');

  const collapsed = unitCube();
  collapsed.positions.set([1, 0, 0], 0); // vertex 0 moved onto vertex 1
  expect(validateGeometry(collapsed).degenerateTriangles).toBeGreaterThan(0);
  expect(failing(collapsed)).toContain('SOLID-DEGENERATE');
});

test('the degenerate test reads the same in metres and millimetres', () => {
  const metres = makeBox([0, 0, 0], [0.001, 0.001, 0.001]);
  const millimetres = makeBox([0, 0, 0], [1000, 1000, 1000]);
  expect(validateGeometry(metres).degenerateTriangles).toBe(0);
  expect(validateGeometry(millimetres).degenerateTriangles).toBe(0);
});

test('overlapping cubes fail self-intersection; cubes that only touch do not', () => {
  const overlapping = joinMeshes(unitCube(), makeBox([0.5, 0.5, 0.5], [1.5, 1.5, 1.5]));
  expect(failing(overlapping, 2)).toEqual(['SOLID-SELFINT']);

  const stacked = joinMeshes(unitCube(), makeBox([0.25, 0.25, 1], [0.75, 0.75, 2]));
  expect(countSelfIntersections(stacked)).toBe(0);
});

test('an empty mesh is Failed, and an index past the last vertex is refused', () => {
  const empty = { positions: new Float32Array(0), indices: new Uint32Array(0) };
  expect(failing(empty)).toEqual(['SOLID-VOLUME', 'SOLID-PARTS']);
  expect(() => validateGeometry({ positions: new Float32Array(9), indices: new Uint32Array([0, 1, 3]) })).toThrow(RangeError);
});

test('warnings ride beside the label and never change it', () => {
  const report = { ...validateGeometry(unitCube()), warnings: ['WARN-EXAMPLE'] };
  expect(decideExportLabel(report)).toEqual({ label: 'printable', failing: [], warnings: ['WARN-EXAMPLE'] });
});
