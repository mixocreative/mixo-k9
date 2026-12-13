// Makes the orbit camera and gives it the pointer rules of spec §04A: one finger or a left drag orbits, a pinch
// or the wheel zooms, two fingers pan. Nothing needs right-drag or a held key.
// The numbers (distance, limits) come from frameCamera.ts; this file only applies them to Babylon.
import { ArcRotateCamera } from '@babylonjs/core/Cameras/arcRotateCamera';
import type { ArcRotateCameraPointersInput } from '@babylonjs/core/Cameras/Inputs/arcRotateCameraPointersInput';
import { Vector3 } from '@babylonjs/core/Maths/math.vector';
import type { Scene } from '@babylonjs/core/scene';
import { clampTargetM, CLOSE_UP_M, frameBounds, LOWER_BETA_RAD, UPPER_BETA_RAD, zoomAtPoint, type BoundsM, type CameraFrame } from './frameCamera';

// The first look: three-quarters from the front, a little above the back.
const START_ALPHA_RAD = Math.PI / 2 + 0.7;
const START_BETA_RAD = 1.25;
/** Each wheel notch or pinch step moves this share of the current distance, so zoom feels the same at any size. */
const ZOOM_STEP = 0.01;

export interface OrbitCamera {
  camera: ArcRotateCamera;
  /**
   * Sets the limits for a dog with these bounds. With `move`, also puts the camera back on the first look with
   * the whole dog in view; without it (a resize) the person's own view is kept and only clamped.
   */
  frame(bounds: BoundsM, move: boolean): void;
  /** Zooms by `factor` (under 1 is in), at a point on the dog if one is given: the rule is zoomAtPoint's (frameCamera.ts). */
  zoomAt(factor: number, pointM: [number, number, number] | null): void;
  /** Ends a close-up: the orbit is about the dog's middle again, no nearer than its own limit. Does nothing if there was none. */
  endCloseUp(): void;
}

/** Input: the scene. Output: the camera, already listening to the scene's canvas. Side effects: pointer and wheel listeners on the canvas. */
export function createOrbitCamera(scene: Scene): OrbitCamera {
  const camera = new ArcRotateCamera('orbit', START_ALPHA_RAD, START_BETA_RAD, 2, new Vector3(0, 0.3, 0), scene);
  camera.lowerBetaLimit = LOWER_BETA_RAD;
  camera.upperBetaLimit = UPPER_BETA_RAD;
  camera.wheelDeltaPercentage = ZOOM_STEP;
  camera.pinchDeltaPercentage = ZOOM_STEP;
  camera.panningInertia = 0; // a pan that keeps sliding carries the dog off after the fingers lift
  // Second argument off: Babylon would otherwise also pan on Ctrl + left drag, a held key §04A rules out.
  camera.attachControl(false, false);
  // Left button only. Trap (spec §04A): Babylon pans on right-drag by default; the spec rules it out, so the
  // right and middle buttons do nothing here. A mouse reaches every view by orbit and zoom; touch pans with two fingers.
  (camera.inputs.attached.pointers as ArcRotateCameraPointersInput).buttons = [0];

  // Panning moves the target; every frame it is put back inside the dog's box and above the floor (the why is
  // on clampTargetM).
  let panBounds: BoundsM | null = null;
  let framed: CameraFrame | null = null;
  scene.onBeforeRenderObservable.add(() => {
    camera.target.fromArray(clampTargetM([camera.target.x, camera.target.y, camera.target.z], panBounds));
  });

  return {
    camera,
    frame(bounds, move) {
      const aspect = scene.getEngine().getAspectRatio(camera);
      const frame = frameBounds(bounds, camera.fov, aspect);
      framed = frame;
      // Trap: a close-up in progress (zoomAt) keeps its own nearer limit through a resize or a finer mesh arriving.
      if (!(camera.lowerRadiusLimit === CLOSE_UP_M && !move)) camera.lowerRadiusLimit = frame.lowerRadiusM;
      camera.upperRadiusLimit = frame.upperRadiusM;
      panBounds = bounds;
      camera.panningSensibility = frame.panPxPerM;
      camera.minZ = frame.nearM;
      camera.maxZ = frame.farM;
      if (!move) return;
      camera.setTarget(Vector3.FromArray(frame.targetM));
      camera.alpha = START_ALPHA_RAD;
      camera.beta = START_BETA_RAD;
      camera.radius = frame.radiusM;
    },
    zoomAt(factor, pointM) {
      if (!framed) return;
      const next = zoomAtPoint({ targetM: camera.target.asArray() as [number, number, number], radiusM: camera.radius }, factor, pointM, framed);
      // Babylon holds the distance above lowerRadiusLimit every frame: the close-up lowers it, and zooming back
      // out past the orbit's own limit restores it.
      if (factor < 1 && pointM) camera.lowerRadiusLimit = CLOSE_UP_M;
      else if (next.radiusM >= framed.lowerRadiusM) camera.lowerRadiusLimit = framed.lowerRadiusM;
      camera.target.fromArray(next.targetM);
      camera.radius = next.radiusM;
    },
    endCloseUp() {
      if (!framed || camera.lowerRadiusLimit !== CLOSE_UP_M) return;
      camera.lowerRadiusLimit = framed.lowerRadiusM;
      camera.target.fromArray(framed.targetM);
      camera.radius = Math.max(camera.radius, framed.lowerRadiusM);
    },
  };
}
