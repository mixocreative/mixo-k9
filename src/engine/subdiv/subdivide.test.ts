import { describe, expect, it } from 'vitest';
import labrador from './fixtures/labrador_r2.json';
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

// A real head cage: Labrador_r2 from labrador_r3q.blend (2196 quads, 4 loose vertices, 12 creases of 1.0, boundary All, mm),
// Blender 5.2 Subdivision Surface on the cage alone (Multires and armature removed). Measured, not asserted exact.
describe('real head cage (Labrador_r2, mm)', () => {
  const head = labrador as unknown as Case;
  /** Distance from each of ours to the nearest of theirs (a 2 mm grid), sorted ascending. */
  function errors(ours: ArrayLike<number>, theirs: number[]): number[] {
    const grid = new Map<string, number[]>();
    for (let j = 0; j < theirs.length / 3; j++) {
      const key = [0, 1, 2].map((a) => Math.floor(theirs[j * 3 + a] / 2)).join();
      grid.set(key, [...(grid.get(key) ?? []), j]);
    }
    const out: number[] = [];
    for (let i = 0; i < ours.length / 3; i++) {
      const c = [0, 1, 2].map((a) => Math.floor(ours[i * 3 + a] / 2));
      let best = Infinity;
      for (let d = 0; d < 27; d++) {
        for (const j of grid.get(`${c[0] + (d % 3) - 1},${c[1] + (Math.floor(d / 3) % 3) - 1},${c[2] + Math.floor(d / 9) - 1}`) ?? []) {
          best = Math.min(best, Math.hypot(ours[i * 3] - theirs[j * 3], ours[i * 3 + 1] - theirs[j * 3 + 1], ours[i * 3 + 2] - theirs[j * 3 + 2]));
        }
      }
      out.push(best);
    }
    return out.sort((a, b) => a - b);
  }
  // [max mm, p99 mm] bounds, a little above what was measured (plain 0.0002 / 0.0001; limit L1 0.029, L2 0.008, p99 0.0002).
  // The limit maxima sit on the ends of the 12 creased edges (one sharp edge ends there: the README gap).
  const cases = [['level', false, 1, 0.001, 0.0005], ['level', false, 2, 0.001, 0.0005], ['limit', true, 1, 0.05, 0.001], ['limit', true, 2, 0.02, 0.001]] as const;
  for (const [prefix, limit, level, maxBound, p99Bound] of cases) {
    it(`${prefix} ${level}: max <= ${maxBound} mm, p99 <= ${p99Bound} mm`, () => {
      const { map } = subdivide(cageOf(head), level, { limit, keepCorners: false });
      const err = errors(applyMap(map, head.positions, 3), head[`${prefix}${level}` as 'level1']);
      expect(err[err.length - 1]).toBeLessThan(maxBound);
      expect(err[Math.floor(err.length * 0.99)]).toBeLessThan(p99Bound);
    });
  }
});
