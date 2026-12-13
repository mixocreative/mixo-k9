// Runs the 3D viewport on one canvas: engine, scene, studio, camera, the current dog, and keeping the drawing
// the size of the element. The Babylon adapter of spec §11; everything outside src/render/ talks to the scene
// through the `Viewport` this returns. Loaded as its own chunk (ViewportCanvas.tsx), never in the first paint.
import { Engine } from '@babylonjs/core/Engines/engine';
import { Viewport as CameraViewport } from '@babylonjs/core/Maths/math.viewport';
import { Scene } from '@babylonjs/core/scene';
import { buildStudio } from './buildStudio';
import { createOrbitCamera } from './createOrbitCamera';
import { cutBody, driveDog, paintDog, type DogDrive } from './driveDog';
import { capPixelRatio, DRAW_AFTER_CHANGE_MS, DRAW_AFTER_SET_MS, LOWER_BETA_RAD, UPPER_BETA_RAD } from './frameCamera';
import { loadBreedGlb, type LoadedBreed } from './loadBreedGlb';
import { attachPointerTool, type PointerTool } from './pointerTool';
import { showParts, type PartsOnShow, type PartsShape } from './showParts';
import type { CameraView, ViewName } from '../engine/colour/photoProjection';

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
  /**
   * Holds the camera on a named view (it may still zoom, not turn), or lets it go (null). For the owner's
   * photo, which lines up with the dog from its own side only.
   */
  lockView(view: ViewName | null): void;
  /** The camera as the last frame was drawn with it, in numbers the engine's projection reads, and the middle of the dog on show (metres). */
  getView(): { camera: CameraView; middleM: [number, number, number] };
  /** Calls back after every frame that is drawn. Output: a function that stops it. */
  onFrame(callback: () => void): () => void;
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
  // The pointer has an owner other than Babylon's own orbit while a tool is set OR the view is locked: a
  // locked view with no tool gets a tool that does nothing, so the same zoom rules apply and nothing turns.
  let tool: PointerTool | null = null;
  let lockedView: ViewName | null = null;
  const IDLE_TOOL: PointerTool = { begin: () => false, move() {}, end() {}, cancel() {}, probe: () => null };
  const givePointer = () => {
    detachTool?.();
    const owner = tool ?? (lockedView ? IDLE_TOOL : null);
    detachTool = owner && attachPointerTool(canvas, scene, orbit, owner, wake, () => lockedView !== null);
  };
  const turnTo = (view: ViewName) => {
    orbit.camera.alpha = VIEW_ALPHA_RAD[view];
    // From above is as steep as the orbit allows (frameCamera.ts: never quite straight down); the rest are as
    // level as it allows, which is how a person photographs a dog from the side.
    orbit.camera.beta = view === 'top' ? LOWER_BETA_RAD : UPPER_BETA_RAD;
    show();
  };

  // Both set below, with the render loop; fitCanvas runs once before they exist.
  let wake = () => {};
  let show = () => {};
  const fitCanvas = () => {
    // Read every time: the ratio changes when the window moves to another screen or the page is zoomed.
    engine.setHardwareScalingLevel(1 / capPixelRatio(window.devicePixelRatio));
    engine.resize();
    if (dog) orbit.frame(dog.boundsM, false); // a new shape of view moves the zoom limits, not the person's view
    show();
  };
  const resizeObserver = new ResizeObserver(fitCanvas);
  resizeObserver.observe(canvas);
  fitCanvas();

  // Draws on demand: for a short while after anything that can change the picture (a drag, a zoom, a new fit,
  // pose or colour, a resize), and until every shader is ready. A still dog costs no frames: on a phone that is
  // the battery, and in the stage walk's software WebGL an always-drawing dog made every key press six times
  // slower. Trap: anything new that changes the picture must call show() (or wake(), if it glides), or it shows only on the next drag.
  let drawUntilMs = 0;
  // Never shortens what is already asked for: a colour set in the middle of a glide must not stop the glide.
  const drawFor = (ms: number) => { drawUntilMs = Math.max(drawUntilMs, performance.now() + ms); };
  wake = () => drawFor(DRAW_AFTER_CHANGE_MS); // the pointer: a drag or a zoom glides on
  show = () => drawFor(DRAW_AFTER_SET_MS); // something was set: nothing moves after it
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
      show();
      return loaded;
    },
    driveDog(drive) {
      if (dog) driveDog(dog, drive);
      show();
    },
    paintDog(rgb, vertices) {
      if (dog) paintDog(dog, rgb, vertices);
      show();
    },
    setPointerTool(next) {
      tool = next;
      givePointer();
    },
    setView: turnTo,
    lockView(view) {
      const wasLocked = lockedView !== null;
      lockedView = view;
      if (view) turnTo(view);
      if (wasLocked !== (view !== null)) givePointer();
    },
    getView() {
      const box = canvas.getBoundingClientRect();
      const part = orbit.camera.viewport; // measured from the bottom-left corner, as shares of the canvas
      return {
        camera: {
          viewProjection: scene.getTransformMatrix().asArray(),
          rect: { x: part.x * box.width, y: (1 - part.y - part.height) * box.height, width: part.width * box.width, height: part.height * box.height },
          eye: orbit.camera.position.asArray() as [number, number, number],
        },
        middleM: dog ? (dog.boundsM.min.map((min, axis) => (min + dog!.boundsM.max[axis]) / 2) as [number, number, number]) : [0, 0, 0],
      };
    },
    onFrame(callback) {
      const observer = scene.onAfterRenderObservable.add(callback);
      return () => { scene.onAfterRenderObservable.remove(observer); };
    },
    cutBody(indices) {
      if (dog) cutBody(dog, indices);
      show();
    },
    showParts(shape, rgb) {
      parts = showParts(scene, parts, dog?.body ?? null, shape, rgb);
      show();
    },
    setCoveredBottom(share) {
      // Babylon measures a camera viewport from the bottom-left corner, so y = share leaves the top part.
      orbit.camera.viewport = new CameraViewport(0, share, 1, 1 - share);
      if (dog) orbit.frame(dog.boundsM, false); // the person's own view is kept, as on a resize
      show();
    },
    frameDog() {
      if (dog) orbit.frame(dog.boundsM, true);
      show();
    },
    dispose() {
      resizeObserver.disconnect();
      engine.dispose(); // takes the scene, the camera's listeners and the dog with it
    },
  };
}
