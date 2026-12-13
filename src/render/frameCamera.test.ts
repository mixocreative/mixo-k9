import { expect, test } from 'vitest';
import { capPixelRatio, clampTargetM, frameBounds, LOWER_BETA_RAD, MAX_PIXEL_RATIO, UPPER_BETA_RAD, type BoundsM, CLOSE_UP_M, zoomAtPoint } from './frameCamera';

// A Labrador-sized box standing on the floor: 0.25 m wide, 0.6 m tall, 0.9 m long.
const DOG: BoundsM = { min: [-0.125, 0, -0.45], max: [0.125, 0.6, 0.45] };
const FOV_Y_RAD = 0.8;
const sphereRadiusM = Math.hypot(0.25, 0.6, 0.9) / 2;

test('the target is the middle of the dog, above the floor', () => {
  expect(frameBounds(DOG, FOV_Y_RAD, 1.6).targetM).toEqual([0, 0.3, 0]);
});

test('the framed dog fits inside both view angles, wide and narrow', () => {
  for (const aspect of [1440 / 900, 390 / 844]) {
    const { radiusM } = frameBounds(DOG, FOV_Y_RAD, aspect);
    // The half-angle the dog's sphere takes up, seen from the framed distance.
    const dogHalfAngleRad = Math.asin(sphereRadiusM / radiusM);
    expect(dogHalfAngleRad).toBeLessThan(FOV_Y_RAD / 2);
    expect(dogHalfAngleRad).toBeLessThan(Math.atan(Math.tan(FOV_Y_RAD / 2) * aspect));
  }
});

test('an upright phone stands further back than a wide screen', () => {
  expect(frameBounds(DOG, FOV_Y_RAD, 390 / 844).radiusM).toBeGreaterThan(frameBounds(DOG, FOV_Y_RAD, 1440 / 900).radiusM);
});

test('the limits bracket the framed distance and keep the clip planes clear of the dog', () => {
  const frame = frameBounds(DOG, FOV_Y_RAD, 1.6);
  expect(frame.lowerRadiusM).toBeLessThan(frame.radiusM);
  expect(frame.upperRadiusM).toBeGreaterThan(frame.radiusM);
  expect(frame.nearM).toBeLessThan(frame.lowerRadiusM);
  // Zoomed all the way out, the far side of the dog is still inside the far plane.
  // (the target can be panned to a corner of the box, at most one sphere radius from the middle).
  expect(frame.farM).toBeGreaterThan(frame.upperRadiusM + 2 * sphereRadiusM);
});

test('panning keeps the target inside the dog\'s box and above the floor', () => {
  expect(clampTargetM([0.05, 0.3, 0.2], DOG)).toEqual([0.05, 0.3, 0.2]);
  expect(clampTargetM([9, 9, -9], DOG)).toEqual([0.125, 0.6, -0.45]);
  // A dog whose file dips under the floor still never takes the target there; nor does an empty scene.
  expect(clampTargetM([0, -1, 0], { min: [-1, -0.2, -1], max: [1, 1, 1] })).toEqual([0, 0, 0]);
  expect(clampTargetM([3, -1, 4], null)).toEqual([3, 0, 4]);
});

test('framing scales with the dog: a dog twice the size is framed from twice as far', () => {
  const twice: BoundsM = { min: [-0.25, 0, -0.9], max: [0.25, 1.2, 0.9] };
  expect(frameBounds(twice, FOV_Y_RAD, 1.6).radiusM).toBeCloseTo(2 * frameBounds(DOG, FOV_Y_RAD, 1.6).radiusM);
});

test('the camera stays above the floor and off the pole', () => {
  expect(UPPER_BETA_RAD).toBeLessThan(Math.PI / 2);
  expect(LOWER_BETA_RAD).toBeGreaterThan(0);
});

test('the pixel ratio is capped for phones and never below 1', () => {
  expect(capPixelRatio(3)).toBe(MAX_PIXEL_RATIO);
  expect(capPixelRatio(1.5)).toBe(1.5);
  expect(capPixelRatio(0.5)).toBe(1);
});

test('zooming in at a point on the dog keeps that point still on screen; zooming out brings the orbit home', () => {
  const home = frameBounds(DOG, 0.8, 1.6);
  const point: [number, number, number] = [0.1, 0.05, 0.4]; // a front paw
  let view = { targetM: home.targetM, radiusM: home.radiusM };
  // In: the camera, its target and the point stay in line, each distance scaled alike.
  const closer = zoomAtPoint(view, 0.5, point, home);
  expect(closer.radiusM).toBeCloseTo(home.radiusM / 2);
  closer.targetM.forEach((value, axis) => expect(value).toBeCloseTo(point[axis] + (home.targetM[axis] - point[axis]) / 2));
  // All the way in: no nearer than the close-up distance, with the paw (almost) what the camera orbits.
  for (let notch = 0; notch < 60; notch++) view = zoomAtPoint(view, 0.8, point, home);
  expect(view.radiusM).toBe(CLOSE_UP_M);
  view.targetM.forEach((value, axis) => expect(Math.abs(value - point[axis])).toBeLessThan(0.02));
  // With no point under the pointer the orbit's own limit holds, and what it orbits stays.
  expect(zoomAtPoint({ targetM: home.targetM, radiusM: home.radiusM }, 0.001, null, home)).toEqual({ targetM: home.targetM, radiusM: home.lowerRadiusM });
  // Out again: centred on the dog by the framed distance, and never past the far limit.
  for (let notch = 0; notch < 60; notch++) view = zoomAtPoint(view, 1.25, null, home);
  expect(view.radiusM).toBe(home.upperRadiusM);
  view.targetM.forEach((value, axis) => expect(value).toBeCloseTo(home.targetM[axis]));
});
