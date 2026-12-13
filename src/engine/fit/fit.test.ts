import { expect, test } from 'vitest';
import { resolveDogState } from '../resolveDogState';
import { makeTestRig } from '../testRig';
import { listFitControls, resolveMorphWeights } from './applyFit';
import { measureShoulderHeightM } from './measureShoulderHeight';

const KEYS = ['fit.build.min', 'fit.build.max', 'fit.body-length.min', 'fit.body-length.max', 'ear.drop', 'fit.odd.max'];

test('the fit sliders are the min/max pairs the manifest lists, in its order', () => {
  // `ear.drop` is not a pair and `fit.odd` has no min: neither is a slider.
  expect(listFitControls(KEYS)).toEqual([{ id: 'fit.build' }, { id: 'fit.body-length' }]);
  expect(listFitControls([])).toEqual([]);
});

test('one signed value drives the min morph below zero and the max morph above it', () => {
  expect(resolveMorphWeights(KEYS, { 'fit.build': -0.4, 'fit.body-length': 0.7 })).toEqual([0.4, 0, 0, 0.7, 0, 0]);
  expect(resolveMorphWeights(KEYS, {})).toEqual([0, 0, 0, 0, 0, 0]);
});

test('a value past an end is clamped and a value that is not a number is nothing', () => {
  expect(resolveMorphWeights(KEYS, { 'fit.build': 9, 'fit.body-length': Number.NaN })).toEqual([0, 1, 0, 0, 0, 0]);
});

test('a fit weight moves the evaluated mesh by the morph, and the dog stays on the floor', () => {
  const rig = makeTestRig();
  const names = rig.morphs.map((morph) => morph.name);
  const heightOf = (value: number) => Math.max(...Array.from(resolveDogState(rig, resolveMorphWeights(names, { 'fit.tall': value }), null).positions).filter((_, i) => i % 3 === 1));
  expect(heightOf(0)).toBeCloseTo(1, 5);
  expect(heightOf(1)).toBeCloseTo(1.5, 5);
  expect(heightOf(-1)).toBeCloseTo(0.75, 5);
});

test('shoulder height is the top of the skin the shoulder blades carry, above the lowest point', () => {
  const rig = makeTestRig();
  expect(measureShoulderHeightM(rig, [0, 0])).toBe(null); // no shoulder blades in this rig
  rig.skeleton.names = ['hip', 'scapula.L'];
  expect(measureShoulderHeightM(rig, [0, 0])).toBeCloseTo(1, 5);
  expect(measureShoulderHeightM(rig, [0, 1])).toBeCloseTo(1.5, 5);
});
