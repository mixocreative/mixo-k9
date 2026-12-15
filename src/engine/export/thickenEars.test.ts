import { expect, test } from 'vitest';
import { thickenEars } from './thickenEars';
import type { TriangleMesh } from './triangleMesh';
import { validateGeometry } from './validateGeometry';

// A closed slab, `size` square and `thickMm` thick, its faces split into n x n quads so the middle vertices
// have straight up and down normals (a plain 8-corner box has only diagonal corners to measure from).
function makeSlab(size: number, thickMm: number, n: number): TriangleMesh {
  const positions: number[] = [];
  const indices: number[] = [];
  const id = (side: number, i: number, j: number) => side * (n + 1) * (n + 1) + i * (n + 1) + j;
  for (const z of [thickMm / 2, -thickMm / 2]) {
    for (let i = 0; i <= n; i++) for (let j = 0; j <= n; j++) positions.push((i / n) * size, (j / n) * size, z);
  }
  for (let i = 0; i < n; i++) {
    for (let j = 0; j < n; j++) {
      const [a, b, c, d] = [id(0, i, j), id(0, i + 1, j), id(0, i + 1, j + 1), id(0, i, j + 1)];
      indices.push(a, b, c, a, c, d);
      const [e, f, g, h] = [id(1, i, j), id(1, i + 1, j), id(1, i + 1, j + 1), id(1, i, j + 1)];
      indices.push(e, g, f, e, h, g);
    }
  }
  // The four sides, walking the rim so each quad faces out.
  const rim: [number, number][] = [];
  for (let i = 0; i < n; i++) rim.push([i, 0]);
  for (let j = 0; j < n; j++) rim.push([n, j]);
  for (let i = n; i > 0; i--) rim.push([i, n]);
  for (let j = n; j > 0; j--) rim.push([0, j]);
  rim.forEach(([i, j], k) => {
    const [i2, j2] = rim[(k + 1) % rim.length];
    indices.push(id(0, i, j), id(1, i, j), id(1, i2, j2), id(0, i, j), id(1, i2, j2), id(0, i2, j2));
  });
  return { positions: new Float32Array(positions), indices: new Uint32Array(indices) };
}

const middle = (mesh: TriangleMesh, n: number) => {
  const centre = (n / 2) * (n + 1) + n / 2;
  return mesh.positions[centre * 3 + 2] - mesh.positions[((n + 1) * (n + 1) + centre) * 3 + 2];
};

test('a slab thinner than the rule grows to it about its middle, and stays one closed solid', () => {
  const slab = makeSlab(20, 0.4, 8);
  const ear = new Uint8Array(slab.positions.length / 3).fill(1);
  const { mesh, thinnestMm, movedVertices } = thickenEars(slab, ear, 2.5);
  expect(movedVertices).toBeGreaterThan(0);
  expect(middle(mesh, 8)).toBeCloseTo(2.5, 3);
  expect(thinnestMm).not.toBeNull();
  const report = validateGeometry(mesh);
  expect([report.boundaryEdges, report.misorientedEdges, report.selfIntersections]).toEqual([0, 0, 0]);
  expect(slab.positions[2]).toBeCloseTo(0.2, 6); // the input is not changed
});

test('a slab already thicker than the rule is returned as it is', () => {
  const slab = makeSlab(20, 4, 8);
  const ear = new Uint8Array(slab.positions.length / 3).fill(1);
  const result = thickenEars(slab, ear, 2.5);
  expect(result.movedVertices).toBe(0);
  expect(result.mesh).toBe(slab);
  expect(result.thinnestMm).toBeGreaterThanOrEqual(2.5 - 1e-6);
});

test('nothing outside the ear mask moves, and an empty mask measures nothing', () => {
  const slab = makeSlab(20, 0.4, 8);
  const none = thickenEars(slab, new Uint8Array(slab.positions.length / 3), 2.5);
  expect(none).toEqual({ mesh: slab, thinnestMm: null, movedVertices: 0 });
});
