// Runs the 3D viewport on one canvas: engine, scene, studio, camera, the current dog, and keeping the drawing
// the size of the element. The Babylon adapter of spec §11; everything outside src/render/ talks to the scene
// through the `Viewport` this returns. Loaded as its own chunk (ViewportCanvas.tsx), never in the first paint.
import { Engine } from '@babylonjs/core/Engines/engine';
import { Viewport as CameraViewport } from '@babylonjs/core/Maths/math.viewport';
import { Scene } from '@babylonjs/core/scene';
import { buildStudio } from './buildStudio';
import { createOrbitCamera } from './createOrbitCamera';
import { cutBody, driveDog, paintDog, type DogDrive } from './driveDog';
import { capPixelRatio, DRAW_AFTER_CHANGE_MS, LOWER_BETA_RAD } from './frameCamera';
import { loadBreedGlb, type LoadedBreed } from './loadBreedGlb';
import { attachPointerTool, type PointerTool } from './pointerTool';
import { showParts, type PartsOnShow, type PartsShape } from './showParts';
import type { ViewName } from '../state/sessionStore';

// Where the camera sits for each, as the orbit's angles: the dog faces +Z, its left is +X (spec §03).
const VIEW_ALPHA_RAD: Record<ViewName, number> = { front: Math.PI / 2, side: 0, back: -Math.PI / 2, top: Math.PI / 2 };

export interface Viewport {
  /**
   * Replaces the dog on show with this GLB (a URL or its bytes), at real size, and frames it. Rejects if it
   * cannot load. With `keepView` the camera stays where the person put it: the same dog in more detail.
   */
  loadBreedGlb(source: string | ArrayBuffer, keepView?: boolean): Promise<LoadedBreed>;
  /** Shows the dog on show in this fit and pose. Does nothing with no dog. */
  driveDog(drive: DogDrive): void;
  /** Colours the dog on show: r, g, b per vertex, linear light; with `vertices`, only those changed. Does nothing with no dog. */
  paintDog(rgb: Float32Array, vertices?: ArrayLike<number>): void;
  /** Gives presses on the dog to a tool (the brush) instead of the orbit, or back to the orbit (null). pointerTool.ts has the rules. */
  setPointerTool(tool: PointerTool | null): void;
  /** Turns the camera to a named view, keeping its distance and what it looks at. */
  setView(view: ViewName): void;
  /** Draws the body with these triangles (its own, or those left once a swapped part hides its own ear or tail). */
  cutBody(indices: Uint32Array): void;
  /**
   * Shows the swapped ear and tail parts, already posed by the engine (metres, in the dog's space), coloured
   * r, g, b per vertex (linear light); null takes them away. Does nothing with no dog.
   */
  showParts(shape: PartsShape | null, rgb: Float32Array): void;
  /**
   * Says how much of the canvas, from the bottom up (0…1), is under the controls sheet. The dog is then drawn
   * and framed in the part that is left, while the canvas itself still fills the whole view.
   */
  setCoveredBottom(share: number): void;
  /** Puts the camera back on the first look with the whole dog in view. Does nothing with no dog. */
  frameDog(): void;
  dispose(): void;
}

/**
 * Input: a canvas sized by CSS. Output: the running viewport. Throws if the browser has no WebGL.
 * Side effects: a render loop, a ResizeObserver and pointer listeners on the canvas. dispose() ends the loop and
 * the observer; the listeners go with the canvas.
 */
export function startViewport(canvas: HTMLCanvasElement): Viewport {
  // Last argument off: Babylon would draw every device pixel; fitCanvas sets the capped ratio instead.
  const engine = new Engine(canvas, true, undefined, false);
  const scene = new Scene(engine);
  // Trap: before any GLB loads (spec §03). Set later, the loader has already baked a mirror into __root__.
  scene.useRightHandedSystem = true;
  const studio = buildStudio(scene);
  const orbit = createOrbitCamera(scene);
  let dog: LoadedBreed | null = null;
  let parts: PartsOnShow | null = null;
  let detachTool: (() => void) | null = null;

  let wake = () => {}; // set below, with the render loop; fitCanvas runs once before it exists
  const fitCanvas = () => {
    // Read every time: the ratio changes when the window moves to another screen or the page is zoomed.
    engine.setHardwareScalingLevel(1 / capPixelRatio(window.devicePixelRatio));
    engine.resize();
    if (dog) orbit.frame(dog.boundsM, false); // a new shape of view moves the zoom limits, not the person's view
    wake();
  };
  const resizeObserver = new ResizeObserver(fitCanvas);
  resizeObserver.observe(canvas);
  fitCanvas();

  // Draws on demand: for a short while after anything that can change the picture (a drag, a zoom, a new fit,
  // pose or colour, a resize), and until every shader is ready. A still dog costs no frames: on a phone that is
  // the battery, and in the stage walk's software WebGL an always-drawing dog made every key press six times
  // slower. Trap: anything new that changes the picture must call wake(), or it shows only on the next drag.
  let drawUntilMs = 0;
  wake = () => { drawUntilMs = performance.now() + DRAW_AFTER_CHANGE_MS; };
  const wakeOnDrag = (event: PointerEvent) => { if (event.buttons !== 0) wake(); };
  canvas.addEventListener('pointerdown', wake);
  canvas.addEventListener('pointermove', wakeOnDrag);
  canvas.addEventListener('wheel', wake, { passive: true });
  engine.runRenderLoop(() => {
    if (performance.now() < drawUntilMs || !scene.isReady()) scene.render();
  });
  wake();

  return {
    async loadBreedGlb(source, keepView = false) {
      const loaded = await loadBreedGlb(scene, source);
      dog?.dispose();
      parts = showParts(scene, parts, null, null, null); // the parts were fitted to the dog that just left
      dog = loaded;
      studio.placeShadow(loaded.boundsM);
      orbit.frame(loaded.boundsM, !keepView);
      wake();
      return loaded;
    },
    driveDog(drive) {
      if (dog) driveDog(dog, drive);
      wake();
    },
    paintDog(rgb, vertices) {
      if (dog) paintDog(dog, rgb, vertices);
      wake();
    },
    setPointerTool(tool) {
      detachTool?.();
      detachTool = tool && attachPointerTool(canvas, scene, orbit, tool, wake);
    },
    setView(view) {
      orbit.camera.alpha = VIEW_ALPHA_RAD[view];
      // From above is as steep as the orbit allows (frameCamera.ts: never quite straight down); the rest are level.
      orbit.camera.beta = view === 'top' ? LOWER_BETA_RAD : Math.PI / 2 - 0.12;
      wake();
    },
    cutBody(indices) {
      if (dog) cutBody(dog, indices);
      wake();
    },
    showParts(shape, rgb) {
      parts = showParts(scene, parts, dog?.body ?? null, shape, rgb);
      wake();
    },
    setCoveredBottom(share) {
      // Babylon measures a camera viewport from the bottom-left corner, so y = share leaves the top part.
      orbit.camera.viewport = new CameraViewport(0, share, 1, 1 - share);
      if (dog) orbit.frame(dog.boundsM, false); // the person's own view is kept, as on a resize
      wake();
    },
    frameDog() {
      if (dog) orbit.frame(dog.boundsM, true);
      wake();
    },
    dispose() {
      resizeObserver.disconnect();
      engine.dispose(); // takes the scene, the camera's listeners and the dog with it
    },
  };
}
