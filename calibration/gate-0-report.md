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
| Deploy to `https://mixocreative.github.io/mixo-k9/` | `.github/workflows/deploy.yml` | **not run**: Pages is not enabled and the repo is private; waits for the owner |

## WebGL probe

A Babylon engine was created and one frame rendered in each headless browser Playwright ships
(Chromium and WebKit builds of `@playwright/test` 1.66.0), at both sizes.

| Browser | WebGL | Renderer reported | Result |
| --- | --- | --- | --- |
| Chromium, headless | 2 | ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero)), SwiftShader driver) | ok, 1 frame |
| WebKit, headless | 2 | Apple GPU (the name WebKit always reports) | ok, 1 frame |

**What this settles and what it does not.** Headless Chromium drew the frame with SwiftShader, a software
renderer: the same path a CI runner without a GPU takes, so headless software WebGL works with this toolchain
on this machine. **The BUILD-PLAN Environment row "CI runner and whether headless software WebGL works" is not
settled yet**: the probe has not run on a GitHub runner, because the workflow is manual-only until the owner
allows it. The first run of `deploy.yml` settles it; record the runner's renderer line here. Until then the
checks in START-HERE "Before every push" are required locally.

## Not done

- The deploy itself, and so "a fresh clone deploys to the subpath" of the Gate 0 pass line (owner's decision).
- The probe on the CI runner (follows from the above).

## O-TOOLS claims

None settled by this gate.
