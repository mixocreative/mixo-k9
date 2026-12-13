// Draws the viewport's canvas and the one line of words over it (no dog yet, no WebGL, a failed load), starts
// the scene on that canvas and ties it to the project (syncDog.ts), and lays the owner's photo over it
// (PhotoOverlay.tsx) and the posing handles (PoseOverlay.tsx). These three are the only React files in
// src/render/: the scene itself lives outside React.
// Trap: never import Babylon or renderScene.ts statically here. Shell.tsx imports this file, so a static import
// would put the whole engine in the first load; the dynamic import below keeps it in its own chunk.
import { useEffect, useRef, useState } from 'react';
import { t, type StringKey } from '../ui/locale';
import { useBreeds } from '../state/breedStore';
import { PhotoOverlay } from './PhotoOverlay';
import { PoseOverlay } from './PoseOverlay';
import type { Viewport } from './renderScene';

type ViewState = 'empty' | 'dog' | 'noWebgl' | 'failed';

const NOTE: Record<Exclude<ViewState, 'dog'>, StringKey> = {
  empty: 'viewport.loading',
  noWebgl: 'viewport.noWebgl',
  failed: 'viewport.failed',
};

export function ViewportCanvas() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [state, setState] = useState<ViewState>('empty');
  // The running scene, for the photo overlay, which reads the camera from it.
  const [running, setRunning] = useState<Viewport | null>(null);
  // The breed itself could not be fetched or checked: the scene is fine, there is just no dog to show.
  const noBreed = useBreeds((breeds) => breeds.status === 'failed' && !breeds.loaded);

  // Runs once: Shell keeps this component mounted across stage changes, so the scene is never rebuilt by a move.
  useEffect(() => {
    let viewport: Viewport | undefined;
    let stopSync: (() => void) | undefined;
    // Trap: StrictMode (development) runs this effect, its cleanup, then the effect again. `gone` stops the
    // first run from starting an engine on the canvas after its cleanup has already happened.
    let gone = false;
    const show = (next: ViewState) => { if (!gone) setState(next); };

    Promise.all([import('./renderScene'), import('./syncDog')])
      .then(([{ startViewport }, { startDogSync }]) => {
        if (gone) return;
        try {
          viewport = startViewport(canvasRef.current!);
        } catch {
          show('noWebgl');
          return;
        }
        stopSync = startDogSync(viewport, (ok) => show(ok ? 'dog' : 'failed'));
        setRunning(viewport);
        watchCover(viewport);
      })
      .catch((error: unknown) => {
        console.error('[viewport]', error);
        show('failed');
      });

    // On a phone the controls and the step list are a sheet over the bottom of the view (shell.css). The scene
    // is told how much they cover, so the dog is framed in what is left and not hidden behind the sheet.
    // A part counts as the sheet when it spans the view's width; the wide layout's panels float beside the dog.
    const coverWatch = new ResizeObserver(() => measureCover?.());
    let measureCover: (() => void) | undefined;
    const watchCover = (running: Viewport) => {
      const canvas = canvasRef.current!;
      const parts = [...(canvas.closest('.shell')?.querySelectorAll('.controls, .steps') ?? [])];
      let told = 0;
      measureCover = () => {
        const view = canvas.getBoundingClientRect();
        const tops = parts.map((part) => part.getBoundingClientRect()).filter((box) => box.width >= view.width * 0.9 && box.top > view.top).map((box) => box.top);
        const share = view.height > 0 ? Math.min(0.7, Math.max(0, (view.bottom - Math.min(view.bottom, ...tops)) / view.height)) : 0;
        // A pixel of jitter while the sheet lays out is not a change.
        if (Math.abs(share - told) < 0.02) return;
        told = share;
        running.setCoveredBottom(share);
      };
      for (const part of [canvas, ...parts]) coverWatch.observe(part);
    };

    return () => {
      gone = true;
      setRunning(null);
      coverWatch.disconnect();
      stopSync?.();
      viewport?.dispose();
    };
  }, []);

  return (
    <>
      <canvas ref={canvasRef} className="viewport-canvas" data-ui="viewport.canvas" data-state={state} role="img" aria-label={t('viewport.label')} />
      <PhotoOverlay viewport={running} />
      <PoseOverlay viewport={running} />
      {state !== 'dog' && <p className="viewport-note">{t(noBreed && state === 'empty' ? 'viewport.noBreed' : NOTE[state])}</p>}
    </>
  );
}
