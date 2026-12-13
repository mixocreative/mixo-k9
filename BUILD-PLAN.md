# mixo-k9: Build plan

Gates in build order, each with what it delivers and how it is passed. Requirements and contracts are in [TECHNICAL_SPECIFICATION.md](TECHNICAL_SPECIFICATION.md) (cited as §NN); decisions in [DECISIONS.md](DECISIONS.md). A gate's thresholds are written here **before** it runs; a result never moves its own threshold. Gates marked *measurement* set a number from their own result instead of passing against one, and say so.

**Order:** 0 → A → A2 → B → C → D → E → F → G → H → I → **launch**. Everything ships at launch (D-SCOPE-2); the gates only order the work. Gate 0 and Gate A may run in parallel (A needs nothing from 0 except the repo). Every gate's results go into `calibration/gate-<x>-report.md` (fixture, tool versions, measured values, pass/fail, who checked the physical items), and every O-TOOLS claim it settles is marked verified or refuted in DECISIONS with its source.

Every gate uses one template: **Delivers · Entry · Tests · Pass.**

## Environment

Each row blocks the gate in its "Needed by" column until filled.

| Item | Value | Needed by |
| --- | --- | --- |
| Blender | 5.2.0 LTS (D-BLENDER-1) | A |
| Resin slicer and version | | A |
| Resin printer and resin | | A2 |
| FDM slicer, printer, nozzle, filament | | B |
| Mimaki printer and preparation software version (or the print service that runs it) | | A (P0c) |
| Desktop for development and P2 | | B |
| Named Android phone (a low-to-mid model) | | B |
| Named iPhone (oldest supported model) | | B |
| Check runner: this machine (no GitHub Actions, D-CI-1); headless software WebGL works | settled in Gate 0 | 0 |
| Labrador sculpt and licence | | A2 |
| Pug and Dachshund blockouts (rough sculpts) | | A2 |
| Sculpts and licences for the other seven breeds | | C (per breed) |

## Toolchain (pinned in Gate 0)

| Tool | Version rule | Used for | npm script |
| --- | --- | --- | --- |
| Node | 24 LTS | everything | |
| npm | bundled with Node; `package-lock.json` committed | installs | |
| TypeScript, Vite, React | latest stable at Gate 0, exact in lockfile | app | `dev`, `build` |
| Vitest | latest stable | unit tests, goldens | `test` |
| Playwright | latest stable; Chromium, and WebKit as an iPhone proxy | stage walk, T06/T07 | `walk` |
| ajv | latest stable, JSON Schema 2020-12 | schemas, fixtures | `check:schemas` |
| zustand | latest stable | projectStore, sessionStore | |
| Babylon.js (`@babylonjs/core`, `@babylonjs/loaders`) | latest stable | viewport | |
| manifold-3d | latest stable | union, `levelSet` | |
| glTF-Transform, gltfpack | latest stable | `k9 package`, LOD | |
| Guards | plain Node scripts in `tests/guards/` | §04A and §11 guards | `guard` (runs all) |

Exact versions are whatever the lockfile records at Gate 0 and are listed in START-HERE.

## Named tolerances

In `src/engine/limits.ts` (test tolerances kept apart from runtime limits), written before the gates that use them:

| Name | Starting value | Used by |
| --- | --- | --- |
| `VERTEX_PARITY_TOL_M` | 1e-6 | P0, goldens |
| `BOUNDS_TOL_MM` | max(0.1 %, 0.02 mm) | P0, §07 step 9 |
| `GOLDEN_DRIFT_TOL_M` | 1e-5 | goldens |
| `FIT_JOINT_TOL_M` | 1e-3 | fitted goldens |
| `LOD_LANDMARK_TOL_M` | 2e-3 | T07 |
| `CONTACT_TOL_MM` | 0.5 at print size | T01 |
| `REVISION_DRIFT_TOL_M` | 1e-3 | `k9 release` compatible-revision rule |

## Gate 0: walking skeleton

**Delivers** an empty app that already passes its guards, on desktop and phone widths.

Tasks, in order (each commit builds alone):

1. Scaffold Vite + React + TS; pin the toolchain; `npm run build` and `npm test` green.
2. Deploy with `npm run deploy` (local checks, then `dist/` force-pushed to the `gh-pages` branch; no GitHub Actions, D-CI-1) to `https://mixocreative.github.io/mixo-k9/`; Vite `base: "/mixo-k9/"`.
3. Guards, each with a committed failing fixture in `tests/guards/<guard>.bad/` and a test that expects it to fail: import scan; no colour literal or inline style; skill hashes against `vendor/skill-pins.json` (pinned skill commit `4efe2765dd3b2dfdf524adafe4028acda4de9b0f`); schema check of `tests/fixtures/`; one primary per stage; vendored `commits-check.mjs` and `folder-maps.mjs`; `breeds/` size under `BREEDS_BUDGET_MB` (working tree, `_fixture` included).
4. Industrial-minimal look (D-UI-1): copied `tokens.css`, `base.css`; k9 `palette.css`, `industrial.css`, `touch.css`; bundled fonts; wordmark from `python S:/ai/skills/mixo-app-style/wordmark/make_wordmark.py` into `public/wordmark.svg` with a generated-file header.
5. `src/stages/registry.ts` with the §11 table and transitions, `goTo`, the move log, `?where=1`; stages show placeholders; wide and narrow layouts.
6. `src/ui/locale.ts` over the copied `locale-base.ts`; English strings only.
7. Stub schemas in `schemas/` (project, pose, manifest, breeds-index, rig, look, and one per catalogue kind): structural only, `0.1.0`. `catalogue/` with one fixture pose and one fixture colour; the generated index; `loadCatalogue`; the guard that fails on a catalogue id literal in `src/`; the T14 extension test against `breeds/_fixture/` (adding a second fixture item changes no other file and no golden).
8. Stage walk (Playwright) at 1280×800 and 390×844, counted against `tests/stage-walk.count.json`.
9. WebGL probe: a Playwright test that creates a Babylon engine and renders one frame on the check runner (this machine).
10. START-HERE.md (glossary, state map, recipes, exact tool versions); `SIZE-DEBT.md` (records the spec).

**Entry:** none.
**Pass:** a fresh clone builds, deploys to the subpath, passes every guard, and each guard's failing fixture fails; the stage walk visits every shipped stage at both sizes.

## Gate A: calibration

**Delivers** proof that scale and geometry survive Blender → GLB → evaluator → STL → slicer, and early answers on tools and the Mimaki.

- `schemas/rig-0.1.0.json`: calibration-fixture bones only (`root`, `chain_01`…`chain_03`), parents, frame and axes, plus the rig file's own schema.
- `tests/fixtures/calibration/`: generated by `blender -b --python blender/fixtures/make_calibration.py` (committed in the site repo until the asset repo exists): a 100 mm cube, a 100 mm three-bone chain, and a skinned mesh with two morphs, translation animation and a non-identity parent, including one fixture with morph and skin together. `blender/fixtures/dump_reference.py` writes `<name>.reference.json` (evaluated vertex positions per pose, bounds, bone world matrices) for each.
- `breeds/_fixture/`: the skinned fixture packaged by `k9 package`, with one cube golden.
- `evaluateGeometry`, `writeStl(geometry): ArrayBuffer`, `validateGeometry(geometry, profile): ValidationReport` (Gate A subset: finite, degenerate, manifold, winding, components, volume, bounds; self-intersection and feature size come at Gate B); GLB parsing via glTF-Transform.
- `k9 package` (`node tools/k9/package.ts <dir> --id <id>`; npm `package:breed`): manifest, file hashes, `topologyRevision`, `assetRevision`.
- Babylon harness `tests/harness/calibration.html` (run by `npm run walk -- harness`): loads a GLB with `useRightHandedSystem` set and reports `__root__` and timings; also opened manually on the named phones when they are known.

**Entry:** Environment rows for A.

| Test | Fixture and measurement | Pass condition |
| --- | --- | --- |
| P0: scale and parity | calibration fixtures; STL at 1:1 and 1:10 | GLB dimensions are 0.100 m; slicer shows 100 mm and 10 mm within `BOUNDS_TOL_MM`; evaluated vertices match the Blender reference within `VERTEX_PARITY_TOL_M`; orientation correct; `__root__` has no handedness flip. |
| P0t: tools | the skinned fixture | gltfpack keeps morphs and weights and its vertices are a subset of the source (D-STACK-6); Manifold carries a UV and a component-id vertex property through a union; meshopt compression of morph targets loads in Babylon. Each claim verified or refuted. |
| P0c: Mimaki probe | a textured cube, and two overlapping textured cubes, as OBJ + MTL + PNG and as 3MF; the named preparation software; one small print | *Measurement:* records which bundle imports with texture, at the right size, whether overlapping textured shells are unioned by the software, and the printed colour of four swatches. Feeds O-MIMAKI. |

## Gate A2: Blender-only Labrador print

**Delivers** a real posed Labrador printed without the browser, and the numbers that decide what ships per breed. *Measurement gate.* Creates the asset repo.

1. Labrador sculpt into the asset repo (Git LFS; `blender/`, `pins.json`).
2. Rig it: try Rigify's quadruped metarig, then Auto-Rig Pro's dog preset (O-RIG); record which worked and the hours.
3. Author the **full rig** (D-RIG-2): spine, limbs, paws, tail and ear chains, jaw, tongue chain, eyes and eyelids, with the mouth interior, teeth and tongue as closed solids. Check it against every feature that will use it (presets, Rotate joints, Drag paws, face presets, coat attachment); this is the rig frozen as 1.0.0 at Gate B entry. Then the three fit controls (min and max morph each, with joint offsets), one ear and one tail shape, the `belly` region mask, and standing, sitting, lying and a mouth-open pose.
3b. **Prove the rig on contrasting anatomy before freezing it:** fit the same full rig to the Pug and Dachshund blockouts and check jaw open, tongue out and sit on each. Record the hours. Any bone or chain it lacks is added now, before 1.0.0.
4. Self-intersection trials for sit and lie (O-SELF): (a) corrective rest shapes, (b) Manifold `levelSet` narrow band at three voxel sizes, (c) overlapping limb and torso shells. Record detail loss, time and peak memory for each.
5. Export the chosen result as STL; slice; print on resin at the default size; inspect.
6. Export two package candidates (O-MESH): (a) full detail with all morphs, meshopt-compressed; (b) mid-resolution mesh plus displacement map. Record size, and load and export memory in the Gate A harness on the named phones (or the nearest available device).
7. Record hours for every step (O-AUTHOR).

**Entry:** Gate A P0 passed; Environment rows for A2.
**Pass:** a sitting Labrador prints from Blender as a watertight manifold solid without slicer repair; the full rig has been fitted to Labrador, Pug and Dachshund (step 3b) and reviewed against every feature; O-MESH, O-RIG, O-SELF, O-AUTHOR and the byte budget are decided in DECISIONS from the recorded numbers; O-BREEDS is confirmed or cut.

## Gate B: first usable editor (Labrador)

**Delivers** the guided flow for one breed on desktop and phones: Breed (Labrador) → Fit → Colour (base colour, lighter belly) → Pose (launch presets and sliders) → Export (resin and FDM STL, download), with self-intersection resolve, Printable/Failed, save, reopen, autosave and recovery. English only. `k9 build` → `k9 package` → `k9 check` working for one breed.

**Entry:** Gate A2 passed; canine `rig-1.0.0.json` (from the A2 rig), `look-0.x.json` with Labrador's fit and colour ids; O-OBJECT decided; Environment rows for B.

| Test | Fixture and measurement | Pass condition |
| --- | --- | --- |
| P1: resin print | Labrador, closed mouth, standing and sitting, default colours, browser export on desktop | Self-intersection path as O-SELF decided; Printable (watertight manifold); no slicer repair; the print passes visual and dimensional inspection. |
| P1f: FDM print | Labrador standing; FDM coupons (feature, gap, connection) | Slices without repair; coupons set the FDM values in `limits.ts`; warning fixtures prove each FDM warning fires. |
| P2: desktop budgets | smooth Labrador at two print sizes on the named desktop | *Measurement:* frame rate, peak memory, export time, cancel latency, output size; sets the desktop budgets. |
| P5: phones | the same export on the named Android phone and iPhone | Edit, export and download of the default Labrador at O-SIZE default detail **complete** on both phones with no tab crash. Separately, an oversized workload makes the memory guard stop with "Too detailed for this device" before the limit. *Measurement:* sets the phone budgets and `SDF_MAX_VOXELS`. |

**Pass:** P1, P1f, P2, P5; T02, T05, T06, T07, T08; goldens for every launch preset; O-SIZE recorded from the prints. From this deploy schemas are 1.0.0 (D-MIGRATE-1).

## Gate C: breeds, markings and collars

**Delivers** the breed list with filters and breed switching; Dachshund, Pug and every further breed as its package passes; markings presets, patterns and region colours as catalogue items; collars none, flat and rolled with a tag (Latin and CJK text); the Collar step; 3MF output; all three languages.

**Entry:** Gate B passed; each breed's sculpt and licence; ASSET-PIPELINE's colour requirements in force for every package.

| Test | Fixture and measurement | Pass condition |
| --- | --- | --- |
| P3: portable pose | each launch preset on Labrador, Dachshund and Pug | switching keeps scale and pose intent (T01); contacts within `CONTACT_TOL_MM`. |
| P1c: collar and tag print | flat and rolled collar with a tag (Latin and CJK text), resin and FDM; text coupons per profile | Printable and prints connected; coupons set text minimums; too-small text is warned with fixes. |
| Usability | five people who have not seen the app, each on their own phone, re-create their dog uncoached | every stuck point fixed or logged before launch. |

**Pass:** P3, P1c, T01, T09 (three languages), T11 colour half, T12 and T14 on the breeds and items released so far.

## Gate D: full colour

**Delivers** the Full colour profile: colour transfer (§07), the textured bundle per O-MIMAKI, Print preview for colour.

**Entry:** Gate C passed; P0c recorded; Mimaki row filled.

| Test | Fixture and measurement | Pass condition |
| --- | --- | --- |
| P4: full-colour print | a tricolour dog with collar and tag, plus a swatch card of the real coat colours; Mimaki profile | imports with texture and correct size; markings land where the screen shows them, across seams and on the collar; the owner accepts the swatch card against the screen in daylight (one card per material batch); Mimaki coupons pass; sets the atlas DPI. |

**Pass:** P4 and T10.

## Gate E: face

**Delivers** the Face step: neutral, alert and panting presets, open mouth, teeth and tongue, brachycephalic correctives for Pug. No new bones: the jaw, tongue and eye bones are already in every package (D-RIG-2).

| Test | Fixture and measurement | Pass condition |
| --- | --- | --- |
| P6: tongue print | Labrador and Pug, tongue out, resin | Printable; tongue connected to the mouth floor; thickness warning fires below the coupon minimum. |

**Pass:** P6, T13.

## Gate F: manual posing

**Delivers** Rotate joints and Drag paws (`pose.rotate`, `pose.drag`), FK/IK ownership from the rig file, mirror, reset channels, saved user poses that move between breeds.

**Pass:** T02 including manual edits; P3 rerun with one manually posed, saved pose on three breeds; a manually posed sitting dog exports Printable.

## Gate G: paint

**Delivers** `colour.paint` with region-masked dabs (§04B), per-breed paint kept across breed switches.

**Pass:** paint survives save, reopen, breed switch and back, and a topology change (re-rasterised with a notice); no dab colours a neighbouring region; P4 rerun with a painted patch.

## Gate H: coats, short and medium

**Delivers** procedural short relief and medium clumps (O-COAT), each breed with a coat as a new package id (D-COATSHAPE-2); the Coat step.

| Test | Fixture and measurement | Pass condition |
| --- | --- | --- |
| P2c: coat budgets | a short and a medium coat on the named desktop, Android phone and iPhone, at two print sizes | Printable; the default coated dog at O-SIZE completes export and download on every device class within the budgets set in P2 and P5; the memory guard is tested separately at an oversized coat; coupon and print per category (T04). |

## Gate I: coats, long, curly and corded

**Delivers** long locks, curls and cords per O-COAT. Before it starts, its budget table is written here from Gate H's measurements.

| Test | Fixture and measurement | Pass condition |
| --- | --- | --- |
| P2l: dense coat budgets | a long, a curly and a corded fixture (Komondor fixture) on the three device classes, two print sizes | Printable within the budgets written before the gate; coupon and print per category. |

## Launch

All eight breeds (or the O-BREEDS list as confirmed) released through the asset pipeline with every feature switched on; each passes T11, T12, T13 and T14; O-HOST decided; the full T11 matrix green.

## Breed matrix

| Breed | Tests | Enters at |
| --- | --- | --- |
| Labrador | baseline short coat; first rig and fit | A2, B |
| Dachshund | extreme leg and spine proportions | C |
| Pug | short muzzle, curled tail, brachycephalic correctives | C |
| Chihuahua, Shiba Inu | small and medium smooth breeds | C, as their packages pass |
| Golden Retriever, Toy Poodle, Pomeranian | sculpted long and curly silhouettes | C, as their packages pass |
| Komondor | corded coat fixture only | Gate I (not a launch breed) |
