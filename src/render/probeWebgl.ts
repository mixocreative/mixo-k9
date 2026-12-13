// Proves this browser can run the viewport: creates a Babylon engine, renders one frame, and reports what drew it
// (BUILD-PLAN Gate 0 task 9). Opened by ?probe=webgl; read by tests/walk/webgl-probe.spec.ts.
// Babylon is imported file by file so the probe pulls in the engine, not the whole library.
import { FreeCamera } from '@babylonjs/core/Cameras/freeCamera';
import { Engine } from '@babylonjs/core/Engines/engine';
import { Vector3 } from '@babylonjs/core/Maths/math.vector';
import { Scene } from '@babylonjs/core/scene';

export interface WebglProbeResult {
  ok: boolean;
  /** 2 on every target browser; 1 would mean a fallback worth knowing about. */
  webglVersion?: number;
  /** The GPU or software rasteriser, as the browser names it (SwiftShader, llvmpipe, a real card). */
  renderer?: string;
  vendor?: string;
  /** Scene frames rendered: 1 when the frame was drawn. */
  frames?: number;
  error?: string;
}

/** Input: a canvas in the page. Output: the result; never throws. Side effects: none left (the engine is disposed). */
export function probeWebgl(canvas: HTMLCanvasElement): WebglProbeResult {
  try {
    const engine = new Engine(canvas, false);
    const scene = new Scene(engine);
    new FreeCamera('probe', Vector3.Zero(), scene); // a scene refuses to render without a camera
    scene.render();
    const { renderer, vendor } = engine.getGlInfo();
    const result = { ok: true, webglVersion: engine.webGLVersion, renderer, vendor, frames: scene.getFrameId() };
    engine.dispose();
    return result;
  } catch (error) {
    return { ok: false, error: String(error) };
  }
}

/** Runs the probe in `root` and shows the result as JSON text, where a person or the browser test can read it. */
export function showWebglProbe(root: HTMLElement): void {
  const canvas = document.createElement('canvas');
  canvas.width = 64;
  canvas.height = 64;
  const report = document.createElement('pre');
  report.dataset.ui = 'probe.webgl';
  root.append(canvas, report);
  report.textContent = JSON.stringify(probeWebgl(canvas), null, 2);
}
