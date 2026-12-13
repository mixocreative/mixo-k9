// Gives the pointer to a tool (the brush) while one is set, per spec §04A and DECISIONS D-COLOUR-1: one finger
// or a left drag that starts ON THE DOG goes to the tool; one that starts on empty space turns the view; two
// fingers always turn and pinch-zoom the view; the wheel zooms. Nothing needs right-drag or a held key.
// Zoom here is AT the place on the dog under the pointer or between the fingers (createOrbitCamera.ts zoomAt):
// small markings need the camera a few centimetres from a toe, which the orbit about the dog's middle cannot reach.
// Babylon's own camera control is taken off for as long as the tool is set, so a stroke never also orbits.
import '@babylonjs/core/Culling/ray'; // side effect: scene.createPickingRay
import type { Scene } from '@babylonjs/core/scene';
import type { OrbitCamera } from './createOrbitCamera';

type Vec3 = [number, number, number];

/** What the viewport hands the pointer to. Rays are in the scene's space (metres): origin and direction. */
export interface PointerTool {
  /** A press. Output: true if the tool took it (it landed on the dog); the moves and the end then come here. */
  begin(origin: Vec3, direction: Vec3): boolean;
  move(origin: Vec3, direction: Vec3): void;
  end(): void;
  /** A second finger landed: the press was the start of a two-finger turn. Undo what `begin` and `move` did. */
  cancel(): void;
  /** Where a ray meets the dog (scene space), or null if it misses: what a zoom closes on. Changes nothing. */
  probe(origin: Vec3, direction: Vec3): Vec3 | null;
}

/** Radians of orbit per pixel dragged, as Babylon's own pointer input (its angularSensibility of 1000). */
const ORBIT_RAD_PER_PX = 1 / 1000;
/** Each wheel notch moves this share of the distance. */
const WHEEL_ZOOM = 0.001;

/**
 * Input: the canvas, scene and camera, the tool, and the viewport's wake (draw on demand). Output: a function
 * that gives the pointer back to the camera. Side effects: pointer and wheel listeners on the canvas for as
 * long as the tool is attached; the camera's own control is detached meanwhile.
 * `isTurnLocked`: while it says true the view may zoom but not turn (a photo is laid over the dog, and it only
 * lines up from its own side).
 */
export function attachPointerTool(canvas: HTMLCanvasElement, scene: Scene, orbit: OrbitCamera, tool: PointerTool, wake: () => void, isTurnLocked: () => boolean = () => false): () => void {
  const { camera } = orbit;
  camera.detachControl();
  const pointers = new Map<number, { x: number; y: number }>();
  let owner: 'none' | 'tool' | 'view' = 'none';

  const rayAt = (event: { clientX: number; clientY: number }): [Vec3, Vec3] => {
    const box = canvas.getBoundingClientRect();
    const ray = scene.createPickingRay(event.clientX - box.left, event.clientY - box.top, null, camera);
    return [ray.origin.asArray() as Vec3, ray.direction.asArray() as Vec3];
  };
  const spread = () => {
    const [a, b] = [...pointers.values()];
    return Math.hypot(a.x - b.x, a.y - b.y);
  };

  const onDown = (event: PointerEvent) => {
    canvas.setPointerCapture(event.pointerId);
    pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    if (pointers.size === 1) {
      owner = event.button === 0 && tool.begin(...rayAt(event)) ? 'tool' : 'view';
    } else {
      if (owner === 'tool') tool.cancel();
      owner = 'view';
    }
    wake();
  };
  const onMove = (event: PointerEvent) => {
    const last = pointers.get(event.pointerId);
    if (!last) return; // a hover: nothing is pressed
    const [dx, dy] = [event.clientX - last.x, event.clientY - last.y];
    const before = pointers.size === 2 ? spread() : 0;
    pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    if (owner === 'tool') {
      tool.move(...rayAt(event));
    } else {
      // Through the camera's inertial offsets, like its own input: it then applies its limits and the scene's handedness.
      // Two fingers: each moves the view by half its own travel, so together they move it by their middle's.
      const share = pointers.size === 2 ? 0.5 : 1;
      if (!isTurnLocked()) {
        camera.inertialAlphaOffset -= dx * share * ORBIT_RAD_PER_PX;
        camera.inertialBetaOffset -= dy * share * ORBIT_RAD_PER_PX;
      }
      if (before > 0) {
        const [a, b] = [...pointers.values()];
        orbit.zoomAt(before / Math.max(1, spread()), tool.probe(...rayAt({ clientX: (a.x + b.x) / 2, clientY: (a.y + b.y) / 2 })));
      }
    }
    wake();
  };
  const onUp = (event: PointerEvent) => {
    if (!pointers.delete(event.pointerId)) return;
    if (owner === 'tool') tool.end();
    if (pointers.size === 0) owner = 'none';
    else owner = 'view'; // one finger of two lifted: the other goes on turning, it never starts to paint
    wake();
  };
  const onWheel = (event: WheelEvent) => {
    event.preventDefault(); // or the page behind the view scrolls with every notch
    orbit.zoomAt(Math.exp(event.deltaY * WHEEL_ZOOM), tool.probe(...rayAt(event)));
    wake();
  };

  canvas.addEventListener('pointerdown', onDown);
  canvas.addEventListener('pointermove', onMove);
  canvas.addEventListener('pointerup', onUp);
  canvas.addEventListener('pointercancel', onUp);
  canvas.addEventListener('wheel', onWheel, { passive: false });
  return () => {
    if (owner === 'tool') tool.end();
    canvas.removeEventListener('pointerdown', onDown);
    canvas.removeEventListener('pointermove', onMove);
    canvas.removeEventListener('pointerup', onUp);
    canvas.removeEventListener('pointercancel', onUp);
    canvas.removeEventListener('wheel', onWheel);
    // Second argument off, as createOrbitCamera.ts attaches it: no pan on Ctrl + drag.
    camera.attachControl(false, false);
    orbit.endCloseUp();
    wake();
  };
}
