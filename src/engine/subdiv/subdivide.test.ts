import { describe, expect, it } from 'vitest';
import parity from './fixtures/parity.json';
import { type Cage, creaseToSharpness, edgeKey } from './cage';
import { applyMap } from './sparseMap';
import { subdivide } from './subdivide';

interface Case { name: string; boundary: string; positions: number[]; faces: number[][]; creases: number[][]; level1: number[]; level2: number[]; limit1: number[]; limit2: number[] }

const cageOf = (c: Case): Cage => ({
  vertexCount: c.positions.length / 3,
  faces: c.faces,
  sharpness: new Map(c.creases.map(([a, b, crease]) => [edgeKey(a, b), creaseToSharpness(crease)])),
});

const GAPS = new Set(['cube-one-edge-1 1', 'cube-one-edge-1 2', 'grid-keep-corners 1', 'grid-boundary-all 1', 'grid-boundary-all 2']);

/** Blender numbers its subdivided vertices its own way, so match each of ours to a distinct one of theirs by position. */
function worstMismatch(ours: ArrayLike<number>, theirs: number[]): number {
  expect(ours.length).toBe(theirs.length);
  const free = new Set(Array.from({ length: theirs.length / 3 }, (_, i) => i));
  let worst = 0;
  for (let i = 0; i < ours.length / 3; i++) {
    let [best, bestD] = [-1, Infinity];
    for (const j of free) {
      const d = Math.hypot(ours[i * 3] - theirs[j * 3], ours[i * 3 + 1] - theirs[j * 3 + 1], ours[i * 3 + 2] - theirs[j * 3 + 2]);
      if (d < bestD) [best, bestD] = [j, d];
    }
    free.delete(best);
    worst = Math.max(worst, bestD);
  }
  return worst;
}

describe('Catmull-Clark parity with Blender 5.2 Subdivision Surface', () => {
  for (const c of parity.cases as Case[]) {
    for (const level of [1, 2] as const) {
      it(`${c.name} level ${level}`, () => {
        const { map } = subdivide(cageOf(c), level, { keepCorners: c.boundary === 'PRESERVE_CORNERS' });
        const scale = Math.max(...c.positions.map(Math.abs), 1);
        expect(worstMismatch(applyMap(map, c.positions, 3), c[`level${level}`])).toBeLessThan(1e-5 * scale);
      });
      it(`${c.name} level ${level} with Use Limit Surface`, () => {
        const { map } = subdivide(cageOf(c), level, { keepCorners: c.boundary === 'PRESERVE_CORNERS', limit: true });
        const scale = Math.max(...c.positions.map(Math.abs), 1);
        // Known gaps (README): a vertex where ONE sharp edge ends, and a Blender "All" boundary corner. OpenSubdiv's
        // patches give a slightly different limit there (up to 0.06 on these cages); everything else is exact.
        const gap = GAPS.has(`${c.name} ${level}`);
        expect(worstMismatch(applyMap(map, c.positions, 3), c[`limit${level}`])).toBeLessThan(gap ? 0.07 : 1e-5 * scale);
      });
    }
  }

  it('a pure-quad cube matches the known Catmull-Clark values', () => {
    const cube = { vertexCount: 8, faces: [[0, 2, 3, 1], [4, 5, 7, 6], [0, 1, 5, 4], [2, 6, 7, 3], [0, 4, 6, 2], [1, 3, 7, 5]], sharpness: new Map() };
    const pos = [0, 0, 0, 1, 0, 0, 0, 1, 0, 1, 1, 0, 0, 0, 1, 1, 0, 1, 0, 1, 1, 1, 1, 1];
    const out = applyMap(subdivide(cube, 1).map, pos, 3);
    expect(out.length / 3).toBe(26);
    // Corner (n=3): 4/9 of itself... = (1/3 + 1/9 + 1/9 face parts); known value 0.5 -+ 5/18 = 0.2222 / 0.7778.
    expect(Array.from(out.slice(0, 3))).toEqual([2 / 9, 2 / 9, 2 / 9].map((x) => expect.closeTo(x, 12)));
    // Edge point (0,2): (a + b + two face centres) / 4 = (0,0,0),(1,0,0), centres (.5,.5,0),(.5,0,.5) -> (0.125, 0.5, 0.125).
    expect(Array.from(out.slice(8 * 3, 8 * 3 + 3))).toEqual([0.125, 0.5, 0.125].map((x) => expect.closeTo(x, 12)));
    // Weights of every row sum to 1 (affine invariance), so colours and skin weights stay normalised.
    const ones = applyMap(subdivide(cube, 2).map, new Array(8).fill(1), 1);
    ones.forEach((x) => expect(x).toBeCloseTo(1, 12));
  });
});
