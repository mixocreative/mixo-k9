# Gate 0 report: walking skeleton

Template: BUILD-PLAN "Gate 0". Run on 2026-12-14 on the development desktop (Windows 11, Node 24.22.3,
npm 11.19.1), from a clean `npm ci`. Tool versions: START-HERE "Tool versions" (the lockfile is the truth).
Nothing here needed a physical check.

## Results

| Check | Command | Result |
| --- | --- | --- |
| Build under the subpath | `npm run build`, then `vite preview` at `/mixo-k9/` | pass |
| Unit tests | `npm test` | pass |
| Every guard on the repo | `npm run guard` | pass |
| Every guard fails on its `.bad` fixture | `npm test` (`tests/guards/guards.test.ts`) | pass |
| Stage walk, 1280×800 and 390×844 | `npm run walk` | pass in Chromium and WebKit; check counts in `tests/stage-walk.count.json` |
| WebGL probe | `npm run walk` (`tests/walk/webgl-probe.spec.ts`) | pass, see below |
| Deploy to `https://mixocreative.github.io/mixo-k9/` | `npm run deploy` (`tools/deploy.mjs`) | owner made the repo public 2026-12-14; Pages serves `gh-pages`; no GitHub Actions (D-CI-1) |

## WebGL probe

A Babylon engine was created and one frame rendered in each headless browser Playwright ships
(Chromium and WebKit builds of `@playwright/test` 1.66.0), at both sizes.

| Browser | WebGL | Renderer reported | Result |
| --- | --- | --- | --- |
| Chromium, headless | 2 | ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero)), SwiftShader driver) | ok, 1 frame |
| WebKit, headless | 2 | Apple GPU (the name WebKit always reports) | ok, 1 frame |

**What this settles and what it does not.** Headless Chromium drew the frame with SwiftShader, a software
renderer: the same path a CI runner without a GPU takes, so headless software WebGL works with this toolchain
on this machine. This machine is the only check runner (DECISIONS D-CI-1: no GitHub Actions), so the BUILD-PLAN Environment
row is settled: headless software WebGL works here, and `npm run deploy` runs the probe before every publish.

## Not done

- The deploy itself, and so "a fresh clone deploys to the subpath" of the Gate 0 pass line (owner's decision).
- The probe on the CI runner (follows from the above).

## O-TOOLS claims

None settled by this gate.
