// The software half of Gate A P0: a 0.1 m fixture, scaled, written as STL, read back and checked.
import { expect, test } from 'vitest';
import { boundsTolMm, MM_PER_M, VERTEX_PARITY_TOL_M } from '../limits';
import { decideExportLabel } from './decideExportLabel';
import { readStl } from './readStl';
import { exportCubeAt } from './testMeshes';
import { validateGeometry } from './validateGeometry';
import { writeStl } from './writeStl';

test.each([[1, 100], [10, 10]])('at 1:%i the STL of a 0.1 m cube re-imports as a Printable %i mm cube', (oneTo, sizeMm) => {
  const reimported = readStl(writeStl(exportCubeAt(oneTo)));
  const report = validateGeometry(reimported);
  expect(decideExportLabel(report).label).toBe('printable');
  for (const axis of [0, 1, 2]) {
    expect(Math.abs(report.bounds.max[axis] - report.bounds.min[axis] - sizeMm)).toBeLessThanOrEqual(boundsTolMm(sizeMm));
  }
  expect(Math.abs(report.signedVolume - sizeMm ** 3) / sizeMm ** 3).toBeLessThan(1e-3);
});

test('the STL round trip welds corners back to 8 vertices and moves none', () => {
  const writtenMm = exportCubeAt(1);
  const reimported = readStl(writeStl(writtenMm));
  expect(reimported.positions.length).toBe(8 * 3);
  // Welding renumbers the vertices, so compare corner by corner through the triangles.
  writtenMm.indices.forEach((vertex, corner) => {
    for (const axis of [0, 1, 2]) {
      const drift = reimported.positions[reimported.indices[corner] * 3 + axis] - writtenMm.positions[vertex * 3 + axis];
      expect(Math.abs(drift)).toBeLessThanOrEqual(VERTEX_PARITY_TOL_M * MM_PER_M);
    }
  });
});

test('the STL is binary, sized by its triangle count, and a cut file is refused', () => {
  const stl = writeStl(exportCubeAt(1));
  expect(stl.byteLength).toBe(80 + 4 + 12 * 50);
  expect(new TextDecoder().decode(stl.slice(0, 5))).not.toBe('solid');
  // The first triangle is on the z = min face, wound outward: its normal points down z.
  expect([84, 88, 92].map((at) => new DataView(stl).getFloat32(at, true))).toEqual([0, 0, -1]);
  expect(() => readStl(stl.slice(0, -1))).toThrow(RangeError);
  expect(() => readStl(new ArrayBuffer(10))).toThrow(RangeError);
});
