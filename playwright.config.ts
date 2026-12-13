// Browser tests (npm run walk): the stage walk and the WebGL probe, run against the production build served
// under /mixo-k9/ by `vite preview`. Build first (`npm run build`): the preview serves dist/ as it is.
import { defineConfig } from '@playwright/test';

// The two sizes of BUILD-PLAN Gate 0. The narrow one is a touch phone, so `(pointer: coarse)` matches and
// touch.css applies. WebKit stands in for iPhone, where every browser is WebKit (D-PLATFORM-1).
const WIDE = { viewport: { width: 1280, height: 800 } };
const NARROW = { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true };

// Two checkouts on one machine (git worktrees) must not test each other's build: each gives its own port.
const PORT = process.env.K9_WALK_PORT ?? '4173';

export default defineConfig({
  testDir: 'tests/walk',
  outputDir: 'test-results',
  fullyParallel: true,
  // Two at a time: the paint, photo and stage walks each export a real dog, and four of them at once on one
  // machine ran the phone stage walk (2.3 min alone, in software WebGL) past its timeout. Measured 2026-12-14.
  workers: 2,
  forbidOnly: !!process.env.CI,
  reporter: 'list',
  timeout: 180_000,
  // Four browsers load a megabyte of 3D engine and a real dog at once, on the one machine that runs the checks
  // (D-CI-1). An assertion waits this long before it fails; a passing one returns as soon as it is true.
  expect: { timeout: 20_000 },
  use: {
    baseURL: `http://localhost:${PORT}/mixo-k9/`,
    // Trap: keys fade between states in .12s. Contrast must be measured on the settled colours, and base.css
    // turns transitions off under reduced motion.
    reducedMotion: 'reduce',
  },
  webServer: {
    command: `npm run preview -- --port ${PORT} --strictPort`,
    url: `http://localhost:${PORT}/mixo-k9/`,
    reuseExistingServer: !process.env.CI,
  },
  projects: [
    { name: 'chromium-wide', use: { browserName: 'chromium', ...WIDE } },
    { name: 'chromium-narrow', use: { browserName: 'chromium', ...NARROW } },
    { name: 'webkit-wide', use: { browserName: 'webkit', ...WIDE } },
    { name: 'webkit-narrow', use: { browserName: 'webkit', ...NARROW } },
  ],
});
