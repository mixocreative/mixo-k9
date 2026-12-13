# Start here

**What this is:** mixoK9, a browser editor where a person makes their own dog and exports it for 3D printing.
Contracts are in [TECHNICAL_SPECIFICATION.md](TECHNICAL_SPECIFICATION.md) (§NN), build order in
[BUILD-PLAN.md](BUILD-PLAN.md), reasons in [DECISIONS.md](DECISIONS.md). The code is at **Gate 0**: an empty app
that passes its guards.

## Run it

Node 24 (`.nvmrc`). Versions are exact in `package.json` (`.npmrc` sets `save-exact`) and `package-lock.json`.

```sh
npm ci
npm run dev        # http://localhost:5173/mixo-k9/
```

## Check a change

```sh
npm run build      # type-check, then the production build
npm test           # unit tests (Vitest); also shows every guard failing on its .bad fixture
npm run guard      # every guard on the repo (tests/guards/README.md lists them)
npm run walk       # browser tests on the built site (run `npm run build` first)
```

`npm run walk` needs the browsers once: `npx playwright install chromium webkit`. It serves `dist/` with
`vite preview` and runs `tests/walk/` in four projects: Chromium and WebKit, each at 1280×800 and at 390×844 as a
touch phone. The stage walk presses every key of every shipped stage and counts its checks against
`tests/stage-walk.count.json`; if you add or remove a stage or key, the count changes and you update that file
in the same commit.

`npm run guard` ends with `commits-check`, which builds every commit not yet on `origin/main` in a scratch
worktree: slow before a push of many commits, instant after it.

### Before every push

CI does not run yet (the workflow is manual-only, see "Deploy"), so these are required locally, in this order:

```sh
npm ci && npm run build && npm test && npm run guard && npm run walk
```

`npm run walk` includes the WebGL probe (`tests/walk/webgl-probe.spec.ts`, or open `?probe=webgl` in any
browser): a Babylon engine renders one frame. It passes locally in headless Chromium (software GL) and WebKit;
whether it passes on the CI runner is recorded in `calibration/gate-0-report.md` once the workflow first runs.
If it fails there, this list stays required before every push (spec §09).

## Stages

Declared once in `src/stages/registry.ts` (ids, kinds, gates and the table of allowed moves); that file is the
truth and `src/stages/README.md` is the map. Every move goes through `goTo(stageId, reason)`, which logs one
line: `[stage] fit -> pose  reason=user  kept=none  discarded=none`. Open the app with `?where=1` to see the
current stage id and every `data-ui` name on screen.

| Id | Kind | What the person does |
| --- | --- | --- |
| `boot` | stage | waits; moves on to `breed` |
| `breed` | stage | picks a breed |
| `fit` | stage | sets proportions, shapes, shoulder height |
| `coat` | stage | coat settings; exists only for a breed with a procedural coat |
| `colour` / `colour.paint` | stage / mode | colours and markings / "Paint patches" |
| `collar` | stage | collar and tag |
| `pose` / `pose.rotate` / `pose.drag` | stage / modes | presets and sliders / "Rotate joints" / "Drag paws" |
| `face` | stage | expression, mouth, tongue |
| `export.setup` | stage | print profile, size, base |
| `export.running` | job state | waits or cancels |
| `export.result` | stage | Printable or Failed; edit or export again |
| `project.open`, `project.recover`, `diagnostics` | dialogs | over the current stage |
| `dev.assetPreview` | stage | development builds only |

At Gate 0 every stage is a placeholder drawn by `src/stages/Shell.tsx`.

## The look

Industrial, minimal, light only (D-UI-1), from the mixo-app-style skill. `src/ui/styles/index.css` is the one
entry and states the load order. `tokens.css` and `base.css` are pinned copies; `palette.css` is the only file
with colour values; `industrial.css` is k9's own (the skill ships none) and says what is deliberately left out.
`public/wordmark.svg` is generated: `npm run gen:wordmark` (owner's machine: Python, fonttools, the skill folder).

## Deploy

The site is built for the subpath `/mixo-k9/` (Vite `base`), for `https://mixocreative.github.io/mixo-k9/`.

- **Not deployed yet.** `.github/workflows/deploy.yml` runs only when started by hand, and GitHub Pages is not
  enabled. **The owner must enable it**: repo Settings → Pages → Source "GitHub Actions". The repo is private, so
  check what the plan allows and that publishing is wanted (spec §01: served assets are public). Then run the
  workflow from the Actions tab, and add the `push` trigger once it has passed.
- Until then, check the subpath build locally: `npm run build && npm run preview`, open
  `http://localhost:4173/mixo-k9/`.

## Tool versions

The lockfile is the truth; this table is the copy BUILD-PLAN "Toolchain" asks for. Change both in one commit.

| Tool | Version | Used for |
| --- | --- | --- |
| Node | 24 LTS (built on 24.22.3, npm 11.19.1) | everything |
| TypeScript | 7.0.2 | type-check (`tsc --noEmit`) |
| Vite / @vitejs/plugin-react | 8.4.2 / 6.3.1 | dev server, build |
| React, react-dom | 19.3.1 | panels |
| Vitest | 5.1.2 | unit tests |
| Playwright (`@playwright/test`) | 1.66.0 | stage walk, WebGL probe |
| ajv | 8.20.0 | JSON Schema 2020-12 |
| zustand | 5.1.0 | stores |
| Babylon.js (`@babylonjs/core`, `@babylonjs/loaders`) | 9.39.0 | viewport |
| manifold-3d | 4.0.0 | pinned now, first used at Gate A |
| glTF-Transform (`@gltf-transform/core`) | 4.5.1 | pinned now, first used at Gate A |
| gltfpack | 1.3.0 | pinned now, first used at Gate A |
| Fonts (`@fontsource/atkinson-hyperlegible-next`, `@fontsource/roboto-mono`) | 5.3.1 | bundled faces |

## Gate 0 assumptions

Where the spec was open, the simplest reading was taken. Each is a choice to confirm or change, not a decision.

1. **Whole toolchain pinned in the first commit**, including the three packages nothing imports until Gate A
   (BUILD-PLAN says "pinned in Gate 0"). Only `@gltf-transform/core` of glTF-Transform is installed; its
   `functions` and `extensions` packages are added by the gate that first needs them.
2. **`BOUNDS_TOL_MM` is the function `boundsTolMm(sizeMm)`** in `src/engine/limits.ts`, because its value
   (max of 0.1 % and 0.02 mm) depends on the size being checked.
3. **"One primary per stage" is checked in two halves.** The guard is static: the `primary` class is written
   in one component and drawn in one place. The stage walk checks that exactly one is visible on screen.
4. **The skill's `locale.ts` is copied as `src/ui/locale-base.ts`** (the name the spec uses); the pin records
   both names. The human-code scripts are pinned at that skill's current commit, `4a89af02`, since the spec
   names no commit for them.
5. **Stylesheet order has one file the spec does not list**: `shell.css` (k9's layout) loads between `base.css`
   and `industrial.css`. The order is written once, in `src/ui/styles/index.css`.
6. **Fonts come from the `@fontsource` packages** (Latin subsets, woff2 with a woff fallback), bundled by Vite;
   their licence files are copied to `public/licences/`. The Roboto Mono package ships the SIL OFL text, which
   is what is shipped here (the skill's table says Apache 2.0).
7. **The wordmark is drawn as a CSS mask** of `public/wordmark.svg`, so it takes `--brand` without pasting the
   generated paths into a component. Its aspect ratio is repeated in `shell.css` (the trap is named there).
8. **Palette values beyond the ones the skill names** (the blue accent, hairlines, muted, note, status colours,
   `--k9-region`) are picks made here, in `src/ui/styles/palette.css`. The owner should look at them.
9. **A stage's root handle is `<stageId>.root`** (the spec says `<stageId>.<part>` for roots and controls).
   Without the suffix a mode's root (`pose.rotate`) and a control of its stage could share a name.
10. **A mode is entered only from its stage and Done returns to it**; the spec's transition rules do not
    mention modes.
11. **`boot` → `breed` is logged with reason `restore`** (nothing to restore). The closed reason list has no
    "first run".
12. **Dialogs open over any stage or mode except `boot`, and not over the running export.** With no header
    menu yet, their doors are placeholder keys in each stage's controls.
13. **Not built, because they are features of later gates:** the header's New, Open, Save and language menu;
    the "Print with" readout; view keys; dragging the narrow sheet to full height; `restore` and `capability`
    moves. `export.running` has two stand-in keys for "export finishes" and "export fails" until a worker
    exists.
14. **English only, and no language detection yet.** `src/ui/locale.ts` has the three-language structure
    (`t(key, locale)` falls back to English) and re-exports the skill's rule, but nothing calls `loadLocale`
    until the language menu and the zh-Hant and ja catalogs ship: `<html lang>` stays `en`.
15. **Catalogue versions are whole numbers** (`catalogue/poses/<id>/1.json`), matching the spec's `sit@1`
    references. `catalogue/index.json` is generated before dev, build and test and is **not committed**.
16. **`schemas/rig-0.1.0.json` and `look-0.1.0.json` are vocabularies written as JSON Schema `$defs`** (bone,
    chain, control, capability; fit control, shape, region ids), plain strings for now; the other schemas point
    at them. Every stub pins `schemaVersion` to `0.1.0`.
17. **`breeds/_fixture/` is a manifest only** (no mesh until Gate A2 has an exporter) and **is not listed in
    `breeds/breeds.json`**, which is `{}`; tests reach the fixture by path.
18. **`loadCatalogue` is not wired to the browser yet**: no stage lists content at Gate 0, so only tests call
    it. It takes the index and a reader, so Gate B adds the fetch without changing it.
19. **The walk's count must match exactly**, not only "not drop": a higher count also fails, with a message
    saying to update `tests/stage-walk.count.json`. Presses made only to get to a stage are counted too.
20. **The narrow size runs as a touch phone** (`hasTouch`, `isMobile`), so `(pointer: coarse)` matches and the
    44 px check runs; the wide size has a fine pointer and hovers each key before measuring contrast.
21. **The WebGL probe is a mode of the app page** (`?probe=webgl` draws one Babylon frame instead of the app),
    not a second HTML entry. Babylon loads only then, as its own chunk (about 0.6 MB; Vite's size warning at
    build is that chunk).
22. **A fixture is matched to its schema by folder name**: `tests/fixtures/<name>/*.json` against
   `schemas/<name>.schema.json`.
