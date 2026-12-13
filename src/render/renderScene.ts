// Runs the 3D viewport on one canvas: engine, scene, studio, camera, the current dog, and keeping the drawing
// the size of the element. The Babylon adapter of spec §11; everything outside src/render/ talks to the scene
// through the `Viewport` this returns. Loaded as its own chunk (ViewportCanvas.tsx), never in the first paint.
import { Engine } from '@babylonjs/core/Engines/engine';
import { Scene } from '@babylonjs/core/scene';
import { buildStudio } from './buildStudio';
import { createOrbitCamera } from './createOrbitCamera';
import { capPixelRatio } from './frameCamera';
import { loadBreedGlb, type LoadedBreed } from './loadBreedGlb';

export interface Viewport {
  /** Replaces the dog on show with the GLB at `url`, at real size, and frames it. Rejects if it cannot load. */
  loadBreedGlb(url: string): Promise<LoadedBreed>;
  /** Puts the camera back on the first look with the whole dog in view. Does nothing with no dog. */
  frameDog(): void;
  dispose(): void;
}

/**
 * Input: a canvas sized by CSS. Output: the running viewport. Throws if the browser has no WebGL.
 * Side effects: a render loop, a ResizeObserver and pointer listeners on the canvas, all ended by dispose().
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

  const fitCanvas = () => {
    // Read every time: the ratio changes when the window moves to another screen or the page is zoomed.
    engine.setHardwareScalingLevel(1 / capPixelRatio(window.devicePixelRatio));
    engine.resize();
    if (dog) orbit.frame(dog.boundsM, false); // a new shape of view moves the zoom limits, not the person's view
  };
  const resizeObserver = new ResizeObserver(fitCanvas);
  resizeObserver.observe(canvas);
  fitCanvas();

  // shortcut: draws every frame, also when nothing moves. Draw on demand (camera moved, dog changed) when
  // battery use on phones is measured at Gate B.
  engine.runRenderLoop(() => scene.render());

  return {
    async loadBreedGlb(url) {
      const loaded = await loadBreedGlb(scene, url);
      dog?.dispose();
      dog = loaded;
      studio.placeShadow(loaded.boundsM);
      orbit.frame(loaded.boundsM, true);
      return loaded;
    },
    frameDog() {
      if (dog) orbit.frame(dog.boundsM, true);
    },
    dispose() {
      resizeObserver.disconnect();
      engine.dispose(); // takes the scene, the camera's listeners and the dog with it
    },
  };
}
