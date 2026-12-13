// Draws the viewport's canvas and the one line of words over it (no dog yet, no WebGL, a failed load), and
// starts the scene on that canvas. The only React file in src/render/: the scene itself lives outside React.
// Trap: never import Babylon or renderScene.ts statically here. Shell.tsx imports this file, so a static import
// would put the whole engine in the first load; the dynamic import below keeps it in its own chunk.
import { useEffect, useRef, useState } from 'react';
import { t, type StringKey } from '../ui/locale';
import type { Viewport } from './renderScene';

type ViewState = 'empty' | 'dog' | 'noWebgl' | 'failed';

const NOTE: Record<Exclude<ViewState, 'dog'>, StringKey> = {
  empty: 'placeholder.viewport',
  noWebgl: 'viewport.noWebgl',
  failed: 'viewport.failed',
};

// The stand-in dog until breed packages load (Gate B): shown on the dev server, or with ?dev=1 on any build.
// A production page without the flag shows no dog.
const DEV_DOG_URL = import.meta.env.DEV || new URLSearchParams(location.search).get('dev') === '1'
  ? `${import.meta.env.BASE_URL}dev/test-dog.glb`
  : null;

export function ViewportCanvas() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [state, setState] = useState<ViewState>('empty');

  // Runs once: Shell keeps this component mounted across stage changes, so the scene is never rebuilt by a move.
  useEffect(() => {
    let viewport: Viewport | undefined;
    // Trap: StrictMode (development) runs this effect, its cleanup, then the effect again. `gone` stops the
    // first run from starting an engine on the canvas after its cleanup has already happened.
    let gone = false;
    const show = (next: ViewState) => { if (!gone) setState(next); };

    import('./renderScene')
      .then(({ startViewport }) => {
        if (gone) return;
        try {
          viewport = startViewport(canvasRef.current!);
        } catch {
          show('noWebgl');
          return;
        }
        if (DEV_DOG_URL) return viewport.loadBreedGlb(DEV_DOG_URL).then(() => show('dog'));
      })
      .catch((error: unknown) => {
        console.error('[viewport]', error);
        show('failed');
      });

    return () => {
      gone = true;
      viewport?.dispose();
    };
  }, []);

  return (
    <>
      <canvas ref={canvasRef} className="viewport-canvas" data-ui="viewport.canvas" data-state={state} role="img" aria-label={t('viewport.label')} />
      {state !== 'dog' && <p className="viewport-note">{t(NOTE[state])}</p>}
    </>
  );
}
