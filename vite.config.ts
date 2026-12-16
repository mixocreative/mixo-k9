// Build and test configuration for the app (Vite + Vitest share this file).
import { cpSync, createReadStream, existsSync, mkdirSync, statSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import react from '@vitejs/plugin-react';
import type { Plugin } from 'vite';
import { defineConfig } from 'vitest/config';

const BASE = '/mixo-k9/';

/**
 * Serves breeds/ (built packages and the live index, spec §08) at <base>breeds/: straight from the folder on
 * the dev server, copied into dist/ by the build. It is not in public/ because breeds/ is written by
 * `npm run package:breed` at the repo root and read there by the tests and guards.
 * Trap: `_fixture` (the test breed) is left out of the build; it is not in breeds.json and must never ship.
 * K9_BREEDS_ROOT serves a test package root instead, on the dev server only (base v2: `.tmp/dogbuild/v2/breeds`,
 * launch config `k9-v2-dev`); the build always copies breeds/, so a test package can never ship.
 */
function serveBreeds(): Plugin {
  const root = path.resolve('breeds');
  const served = path.resolve(process.env.K9_BREEDS_ROOT ?? 'breeds');
  return {
    name: 'k9-serve-breeds',
    configureServer(server) {
      server.middlewares.use(`${BASE}breeds`, (request, response, next) => {
        const file = path.join(served, decodeURIComponent((request.url ?? '').split('?')[0]));
        // Stay inside the served root: a path with `..` must not read the rest of the disk.
        if (!file.startsWith(served + path.sep) || !existsSync(file) || !statSync(file).isFile()) return next();
        response.setHeader('Content-Type', file.endsWith('.json') ? 'application/json' : 'model/gltf-binary');
        createReadStream(file).pipe(response);
      });
    },
    closeBundle() {
      cpSync(root, path.resolve('dist/breeds'), { recursive: true, filter: (source) => !source.includes('_fixture') && !source.endsWith('.md') });
    },
  };
}

/**
 * Dev server only: the pose demo's editor POSTs an edited pose here and it lands in tools/pose-demo/saved/<name>.json,
 * where Claude reads it back into blender/export_pose_demo.py. Never part of a build.
 */
function savePoses(): Plugin {
  const dir = path.resolve('tools/pose-demo/saved');
  return {
    name: 'k9-save-poses',
    apply: 'serve',
    configureServer(server) {
      // owner: "clear cache everytime for this app" - every pose-demo file (page, scripts, GLB) is fetched fresh,
      // so a re-exported dog shows on reload without a hard refresh
      server.middlewares.use(`${BASE}tools/pose-demo`, (_request, response, next) => {
        response.setHeader('Cache-Control', 'no-store');
        next();
      });
      server.middlewares.use(`${BASE}__pose-save`, (request, response) => {
        const name = new URL(request.url ?? '', 'http://x').searchParams.get('name') ?? '';
        // the name becomes a file name: letters, digits, _ and - only, so it cannot leave the folder
        if (request.method !== 'POST' || !/^[a-z0-9_-]{1,40}$/i.test(name)) { response.statusCode = 400; response.end('Name: letters, digits, _ or - only.'); return; }
        let body = '';
        request.on('data', (chunk) => { body += chunk; });
        request.on('end', () => {
          try { JSON.parse(body); } catch { response.statusCode = 400; response.end('Not JSON.'); return; }
          mkdirSync(dir, { recursive: true });
          writeFileSync(path.join(dir, `${name}.json`), body);
          response.end(`tools/pose-demo/saved/${name}.json`);
        });
      });
    },
  };
}

export default defineConfig(({ command }) => ({
  // The GitHub Pages subpath (spec §01 Deployment). Trap: every asset URL is relative to this; a root-absolute
  // path like /wordmark.svg works on the dev server and 404s once deployed.
  base: BASE,
  plugins: [react(), serveBreeds(), savePoses()],
  // The catalogue the app bundles (src/catalogue/shippedCatalogue.ts). K9_CATALOGUE_ROOT swaps in a test catalogue
  // (base v2's parts: `.tmp/dogbuild/v2/catalogue`, written by blender/base_v2/export_parts_v2.py, a whole
  // catalogue with its own index.json) on the dev server and in tests only: a build always bundles catalogue/.
  resolve: { alias: { '@k9-catalogue': path.resolve((command === 'serve' && process.env.K9_CATALOGUE_ROOT) || 'catalogue') } },
  // The export worker imports modules (the engine, the GLB reader), so it is built as an ES module worker.
  worker: { format: 'es' },
  test: {
    // Trap: guard fixtures under tests/guards/*.bad/ hold deliberately broken code; never collect tests from them.
    // `npm run test:slow` runs only the slow files and `npm test` never does: npm names the running script.
    include: process.env.npm_lifecycle_event === 'test:slow' ? ['tests/slow/**/*.slow.ts'] : ['src/**/*.test.ts', 'tests/**/*.test.ts'],
    exclude: ['**/node_modules/**', 'tests/guards/*.bad/**'],
  },
}));
