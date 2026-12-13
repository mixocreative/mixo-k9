import { expect, test } from 'vitest';
import { boundsTolMm } from '../limits';
import { resolvePrintScale, scaleToPrintMm, type PrintSize } from './scale';
import { makeBox } from './testMeshes';
import { measureBounds } from './triangleMesh';

// 0.1 m wide (x), 0.2 m high (y), 0.4 m long (z).
const bodyM = makeBox([0, 0, 0], [0.1, 0.2, 0.4]);
const boundsM = measureBounds(bodyM.positions);

test('a ratio 1:N scales by 1/N whatever the body measures', () => {
  expect(resolvePrintScale({ kind: 'ratio', oneTo: 1 }, boundsM)).toBe(1);
  expect(resolvePrintScale({ kind: 'ratio', oneTo: 10 }, boundsM)).toBe(0.1);
});

test.each([
  ['height', 1], ['length', 2], ['width', 0],
] as const)('a target %s of 50 mm makes that axis 50 mm', (dimension, axis) => {
  const scale = resolvePrintScale({ kind: 'target', dimension, mm: 50 }, boundsM);
  const { min, max } = measureBounds(scaleToPrintMm(bodyM, scale).positions);
  expect(Math.abs(max[axis] - min[axis] - 50)).toBeLessThanOrEqual(boundsTolMm(50));
});

test('sizes that cannot be made are refused', () => {
  const flat = measureBounds(new Float32Array([0, 0, 0, 1, 0, 1]));
  const refused: [PrintSize, typeof boundsM][] = [
    [{ kind: 'ratio', oneTo: 0 }, boundsM],
    [{ kind: 'ratio', oneTo: NaN }, boundsM],
    [{ kind: 'target', dimension: 'height', mm: -5 }, boundsM],
    [{ kind: 'target', dimension: 'height', mm: 50 }, flat],
  ];
  for (const [size, bounds] of refused) expect(() => resolvePrintScale(size, bounds)).toThrow(RangeError);
});

test('scaleToPrintMm leaves the metres mesh alone', () => {
  scaleToPrintMm(bodyM, 0.5);
  expect(measureBounds(bodyM.positions).max).toEqual(boundsM.max);
});
