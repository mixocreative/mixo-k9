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
  expect(none).toEqual({ mesh: slab, thinnestMm: null, movedVertices: 0, thinnestBeforeMm: null });
});

// A closed lens, `size` square, `plateauMm` thick across its middle and tapering to nothing over the outer quarter
// of each side. Its two sheets share the vertices of the rim, as an ear's edge does, so a ray along a normal
// there finds no far sheet and moving along it does not part them.
function makeLens(size: number, plateauMm: number, n: number): TriangleMesh {
  const positions: number[] = [];
  const id = new Map<string, number>();
  const vertex = (i: number, j: number, top: boolean) => {
    const rim = i === 0 || j === 0 || i === n || j === n;
    const key = rim ? `${i}_${j}` : `${i}_${j}_${top}`;
    if (!id.has(key)) {
      id.set(key, positions.length / 3);
      const edge = Math.min(i, j, n - i, n - j) / n;
      positions.push((i / n) * size, (j / n) * size, ((top ? 1 : -1) * plateauMm * Math.min(1, 4 * edge)) / 2);
    }
    return id.get(key)!;
  };
  const indices: number[] = [];
  const quad = (a: number, b: number, c: number, d: number) => {
    for (const tri of [[a, b, c], [a, c, d]]) if (new Set(tri).size === 3) indices.push(...tri);
  };
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
    quad(vertex(i, j, true), vertex(i + 1, j, true), vertex(i + 1, j + 1, true), vertex(i, j + 1, true));
    quad(vertex(i, j, false), vertex(i, j + 1, false), vertex(i + 1, j + 1, false), vertex(i + 1, j, false));
  }
  return { positions: new Float32Array(positions), indices: new Uint32Array(indices) };
}

test('a lens whose sheets meet at a rim comes out at the rule inside, closed at the rim, and does not cross itself', () => {
  const lens = makeLens(12, 0.8, 24);
  const ear = new Uint8Array(lens.positions.length / 3).fill(1);
  const before = validateGeometry(lens);
  expect([before.boundaryEdges, before.selfIntersections]).toEqual([0, 0]);
  const { mesh, thinnestMm, movedVertices } = thickenEars(lens, ear, 2);
  expect(movedVertices).toBeGreaterThan(0);
  expect(thinnestMm).toBeGreaterThanOrEqual(2 * 0.9);
  const after = validateGeometry(mesh);
  expect([after.boundaryEdges, after.misorientedEdges, after.selfIntersections]).toEqual([0, 0, 0]);
  // The rim is where the sheets meet: its vertices stay put to within a tenth of a millimetre (the push is 1 mm), so the ear stays one closed solid there.
  for (let v = 0; v < lens.positions.length / 3; v++) {
    const [x, y] = [lens.positions[v * 3], lens.positions[v * 3 + 1]];
    if (x === 0 || y === 0 || x === 12 || y === 12) expect(Math.hypot(...[0, 1, 2].map((a) => mesh.positions[v * 3 + a] - lens.positions[v * 3 + a]))).toBeLessThan(0.1);
  }
});
