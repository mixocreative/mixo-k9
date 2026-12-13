// Mounts the app into the page; nothing else lives here.
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import './ui/styles/index.css';
import { Shell } from './stages/Shell';

const root = document.getElementById('root')!;
const query = new URLSearchParams(location.search);

if (query.get('probe') === 'webgl') {
  // ?probe=webgl draws one Babylon frame instead of the app and prints the result (src/render/probeWebgl.ts).
  // The import is dynamic so Babylon stays out of the first load: it is its own chunk.
  void import('./render/probeWebgl').then(({ showWebglProbe }) => showWebglProbe(root));
} else {
  // ?where=1 shows the current stage id and every data-ui name on screen (spec §11). CSS does the drawing.
  if (query.get('where') === '1') document.documentElement.dataset.where = '1';
  createRoot(root).render(
    <StrictMode>
      <Shell />
    </StrictMode>,
  );
}
