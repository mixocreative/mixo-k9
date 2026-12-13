// Works out where the orbit camera sits and how far it may go for a dog of a given size: pure numbers, no Babylon,
// so the limits are unit-tested (frameCamera.test.ts). createOrbitCamera.ts applies the result.
// Units: metres and radians, as the names say. The floor is y = 0 and y is up (spec §03 coordinate contract).

/** An axis-aligned box in metres, [x, y, z]. */
export interface BoundsM {
  min: readonly [number, number, number];
  max: readonly [number, number, number];
}

export interface CameraFrame {
  /** The point the camera orbits: the middle of the dog. */
  targetM: [number, number, number];
  /** The distance at which the whole dog fits in the view. */
  radiusM: number;
  lowerRadiusM: number;
  upperRadiusM: number;
  /** Pointer pixels per metre of pan, so a drag across the view moves the dog about one view width. */
  panPxPerM: number;
  nearM: number;
  farM: number;
}

/** Phones report 3 or more; drawing every device pixel there costs frames for no visible gain. */
export const MAX_PIXEL_RATIO = 2;

/** The elevation limits: never quite straight down (the orbit flips there), never at or under the floor. */
export const LOWER_BETA_RAD = 0.15;
export const UPPER_BETA_RAD = Math.PI / 2 - 0.03;

/** Room left around the dog when framed, as a factor on the distance. */
const FRAME_MARGIN = 1.15;
/** Zoom range around the framed distance: in to a paw or the face, out until the dog is a third of the view. */
const CLOSEST_OF_SIZE = 0.4;
/**
 * The closest the camera comes to a point ON the dog it was zoomed in at (zoomAtPoint below), metres: the view
 * is then about 4 cm tall, so an eyebrow dot or one toe can be painted by hand (D-COLOUR-1).
 * Trap: this is not a limit for the orbit about the dog's middle. That close to the middle is inside the dog.
 */
export const CLOSE_UP_M = 0.05;
const FARTHEST_OF_FRAMED = 3;

export function capPixelRatio(devicePixelRatio: number): number {
  return Math.min(Math.max(devicePixelRatio, 1), MAX_PIXEL_RATIO);
}

/**
 * Input: the dog's bounds, the camera's vertical field of view, the view's width / height.
 * Output: the framing and limits. No side effects.
 * The dog is treated as its bounding sphere, so it fits from every orbit angle, not only the first one.
 * Trap: a phone held upright is narrower than it is tall, so the horizontal angle is the tight one there;
 * fitting the vertical angle alone cuts off the head and tail.
 */
export function frameBounds(bounds: BoundsM, fovYRad: number, aspect: number): CameraFrame {
  const size = bounds.max.map((max, axis) => max - bounds.min[axis]);
  const sphereRadiusM = Math.hypot(...size) / 2;
  const halfFovXRad = Math.atan(Math.tan(fovYRad / 2) * aspect);
  const radiusM = (sphereRadiusM * FRAME_MARGIN) / Math.sin(Math.min(fovYRad / 2, halfFovXRad));
  return {
    targetM: [0, 1, 2].map((axis) => (bounds.min[axis] + bounds.max[axis]) / 2) as [number, number, number],
    radiusM,
    lowerRadiusM: sphereRadiusM * CLOSEST_OF_SIZE,
    upperRadiusM: radiusM * FARTHEST_OF_FRAMED,
    panPxPerM: 1000 / radiusM,
    nearM: sphereRadiusM / 100,
    farM: radiusM * FARTHEST_OF_FRAMED + sphereRadiusM * 3,
  };
}

/**
 * Where panning may carry the point the camera orbits: inside the dog's box, and never under the floor.
 * Input: the target and the dog's bounds (null before a dog loads). Output: the nearest allowed point.
 * Trap: a distance limit (Babylon's own panningDistanceLimit) is not enough. It allows the empty corners of the
 * sphere around a long, thin dog, and a close zoom there shows no dog at all. Trap: a target under the floor
 * puts the camera under it too, whatever the elevation limit says.
 */
export function clampTargetM(target: readonly [number, number, number], bounds: BoundsM | null): [number, number, number] {
  const [x, y, z] = bounds ? target.map((value, axis) => Math.min(Math.max(value, bounds.min[axis]), bounds.max[axis])) : target;
  return [x, Math.max(y, 0), z];
}

/**
 * How long the scene keeps drawing after the last change (renderScene.ts draws on demand). Long enough for the
 * orbit camera's glide after a drag to come to rest; Babylon's inertia of 0.9 per frame is below a pixel well
 * inside a second.
 */
export const DRAW_AFTER_CHANGE_MS = 1500;
/**
 * The same after a change that leaves nothing gliding: a new fit, pose, colour, part, view or layout. A few
 * frames, so the new picture is surely on screen.
 * Why not the long one: on a phone every step change resizes the sheet and so re-frames the dog; 1.5 s of
 * frames of the detail mesh per step is battery on a phone, and in the stage walk's software WebGL (30 ms a
 * frame, on the main thread) it doubled the phone walk to over two minutes. Measured 2026-12-14.
 */
export const DRAW_AFTER_SET_MS = 250;

/**
 * Zooms by `factor` (under 1 is in) the way a map does. In, at a point on the dog under the pointer: that point
 * stays where it is on screen, so the camera closes on it and what it orbits moves toward it. Out: what it
 * orbits goes back to `home` in step with the distance, so by the framed distance the whole dog is centred again.
 * Inputs in metres. Output: the new orbit centre and distance. No side effects.
 */
export function zoomAtPoint(
  view: { targetM: [number, number, number]; radiusM: number },
  factor: number,
  pointM: [number, number, number] | null,
  home: { targetM: [number, number, number]; radiusM: number; lowerRadiusM: number; upperRadiusM: number },
): { targetM: [number, number, number]; radiusM: number } {
  if (factor < 1) {
    const radiusM = Math.max(view.radiusM * factor, pointM ? CLOSE_UP_M : Math.min(view.radiusM, home.lowerRadiusM));
    const k = radiusM / view.radiusM;
    return { radiusM, targetM: pointM ? view.targetM.map((value, axis) => pointM[axis] + (value - pointM[axis]) * k) as [number, number, number] : view.targetM };
  }
  const radiusM = Math.min(view.radiusM * factor, home.upperRadiusM);
  const back = view.radiusM >= home.radiusM ? 1 : (radiusM - view.radiusM) / (home.radiusM - view.radiusM);
  return { radiusM, targetM: view.targetM.map((value, axis) => value + (home.targetM[axis] - value) * Math.min(1, back)) as [number, number, number] };
}
