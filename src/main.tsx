// Mounts the app into the page; nothing else lives here.
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import './ui/styles/index.css';
import { Wordmark } from './ui/Wordmark';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <header>
      <Wordmark />
    </header>
  </StrictMode>,
);
