import { expect, test } from 'vitest';
import { boundsTolMm } from './limits';

test('boundsTolMm is 0.1 % of the size, never below the 0.02 mm floor', () => {
  expect(boundsTolMm(100)).toBeCloseTo(0.1);
  expect(boundsTolMm(10)).toBe(0.02);
  expect(boundsTolMm(20)).toBe(0.02);
});
