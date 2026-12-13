// Build and test configuration for the app (Vite + Vitest share this file).
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  // The GitHub Pages subpath (spec §01 Deployment). Trap: every asset URL is relative to this; a root-absolute
  // path like /wordmark.svg works on the dev server and 404s once deployed.
  base: '/mixo-k9/',
  plugins: [react()],
  test: {
    // Trap: guard fixtures under tests/guards/*.bad/ hold deliberately broken code; never collect tests from them.
    include: ['src/**/*.test.ts', 'tests/**/*.test.ts'],
    exclude: ['**/node_modules/**', 'tests/guards/*.bad/**'],
  },
});
