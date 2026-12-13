import { expect, test } from 'vitest';
import { BELLY_LIFT_L } from '../limits';
import { hexToLinear, mixCoatColours, shiftLightness, type Rgb } from './mixCoatColour';

// Five vertices of an authored coat: three of the coat colour, one belly (brightest), one nose (near black).
const COAT: Rgb = [0.5, 0.3, 0.1];
const AUTHORED = Float32Array.from([...COAT, ...COAT, ...COAT, 0.8, 0.6, 0.4, 0.05, 0.03, 0.01]);
const vertex = (colours: Float32Array, i: number) => Array.from(colours.subarray(i * 3, i * 3 + 3));
const near = (actual: number[], expected: number[]) => actual.forEach((value, i) => expect(value).toBeCloseTo(expected[i], 4));

test('hex is read as sRGB and mixed in linear light', () => {
  expect(hexToLinear('#000000')).toEqual([0, 0, 0]);
  expect(hexToLinear('#ffffff')).toEqual([1, 1, 1]);
  // sRGB mid grey is about 21 % linear, not 50 %.
  expect(hexToLinear('#808080')[0]).toBeCloseTo(0.2158, 3);
});

test('lightness moves OKLab L and nothing else; no shift returns the colour', () => {
  near(shiftLightness(COAT, 0), COAT);
  const lighter = shiftLightness(COAT, 0.1);
  const darker = shiftLightness(COAT, -0.1);
  for (let channel = 0; channel < 3; channel++) {
    expect(lighter[channel]).toBeGreaterThan(COAT[channel]);
    expect(darker[channel]).toBeLessThan(COAT[channel]);
  }
  // The ends clamp: never a channel outside 0…1, however far the shift.
  for (const channel of [...shiftLightness(COAT, 5), ...shiftLightness(COAT, -5)]) {
    expect(channel).toBeGreaterThanOrEqual(0);
    expect(channel).toBeLessThanOrEqual(1);
  }
});

test('a base colour replaces the coat, keeps the nose dark and lifts the belly', () => {
  const base = hexToLinear('#5a3a26');
  const mixed = mixCoatColours(AUTHORED, { baseHex: '#5a3a26', lightness: 0, lighterBelly: true });
  near(vertex(mixed, 0), base);
  near(vertex(mixed, 3), shiftLightness(base, BELLY_LIFT_L));
  // The nose was a tenth as bright as the coat, and still is.
  near(vertex(mixed, 4), base.map((channel) => channel * 0.1));
});

test('with the lighter belly off the belly is the base colour', () => {
  const mixed = mixCoatColours(AUTHORED, { baseHex: '#5a3a26', lightness: 0, lighterBelly: false });
  near(vertex(mixed, 3), hexToLinear('#5a3a26'));
});

test('no base colour keeps the breed\'s own coat, and Lightness shifts it', () => {
  near(vertex(mixCoatColours(AUTHORED, { baseHex: null, lightness: 0, lighterBelly: true }), 0), COAT);
  const lighter = mixCoatColours(AUTHORED, { baseHex: null, lightness: 1, lighterBelly: true });
  expect(lighter[0]).toBeGreaterThan(COAT[0]);
  // Past the slider's end is the end.
  expect(Array.from(mixCoatColours(AUTHORED, { baseHex: null, lightness: 7, lighterBelly: true }))).toEqual(Array.from(lighter));
});

test('the input colours are not changed, and a one-colour mesh has no belly to lift', () => {
  const before = Array.from(AUTHORED);
  mixCoatColours(AUTHORED, { baseHex: '#000000', lightness: 0, lighterBelly: true });
  expect(Array.from(AUTHORED)).toEqual(before);
  const flat = Float32Array.from([...COAT, ...COAT]);
  near(vertex(mixCoatColours(flat, { baseHex: null, lightness: 0, lighterBelly: true }), 1), COAT);
});
