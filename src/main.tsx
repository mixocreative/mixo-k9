// Mounts the app into the page; nothing else lives here.
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <h1>mixoK9</h1>
  </StrictMode>,
);
