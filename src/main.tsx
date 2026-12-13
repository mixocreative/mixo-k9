// Mounts the app into the page; nothing else lives here.
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import './ui/styles/index.css';
import { Shell } from './stages/Shell';

// ?where=1 shows the current stage id and every data-ui name on screen (spec §11). CSS does the drawing.
if (new URLSearchParams(location.search).get('where') === '1') document.documentElement.dataset.where = '1';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Shell />
  </StrictMode>,
);
