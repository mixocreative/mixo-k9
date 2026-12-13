# mixo-k9: Build plan

Gates in build order, each with what it delivers and how it is passed. Requirements and contracts are in [TECHNICAL_SPECIFICATION.md](TECHNICAL_SPECIFICATION.md) (cited as §NN); decisions are in [DECISIONS.md](DECISIONS.md). A gate's thresholds are fixed and written here **before** its experiment runs; a result never moves its own threshold.

## Environment (fill before Gate A)

Every pass condition below refers to these names. Empty cells block Gate A.

| Item | Value |
| --- | --- |
| Resin slicer and version | |
| Resin printer and resin | |
| FDM slicer, printer, nozzle and filament | |
| Mimaki full-colour printer and its preparation software version | |
| Integrated-graphics device | |
| High-end desktop | |
| Browsers (R16) | Chrome, Edge, Firefox, Safari: current and previous major |
| CI runner and whether headless software WebGL works | settled in Gate 0 |
| First breed sculpt (Labrador) and its licence | |
| Second breed sculpt (Dachshund) and its licence | |
| Pinned Blender and glTF exporter versions | |

Numeric tolerances (vertex parity, bounds, golden drift) live in `src/engine/limits.ts` as test tolerances, kept separate from runtime limits and from measured results. This plan points at them by name.

## Gate 0: walking skeleton

Delivers the empty but compliant app, so every later gate adds to something that already passes its guards.

- Vite + React + TypeScript app deployed to a GitHub Pages subpath; the `breeds/` size-budget check (placeholder 700 MB) in CI.
- The look decided (DECISIONS.md D-UI-1); `tokens.css`, `base.css` copied at a pinned skill commit; k9 palette; bundled fonts; generated wordmark; `locale.ts` with en, zh-Hant, ja.
- `src/stages/registry.ts` with every §11 stage, `goTo`, the move log, `?where=1`; stages may show placeholders.
- Guards green and each seen failing once: import scan, no colour literals or inline styles, token hash match, palette completeness, one primary per stage, counted stage walk, schema validation of the spec's JSON examples, `commits-check.mjs`, `folder-maps.mjs`.
- `breeds/_fixture/`: a tiny synthetic breed (a few bones, one morph) so CI and agents run without the asset repo; `k9 check` runs one cube golden against it.
- Settle whether the CI runner can run WebGL; if not, write the required local pre-push checks into START-HERE.
- START-HERE.md with glossary, state map and change recipes; `SIZE-DEBT.md` (empty).

**Pass:** a fresh clone builds, deploys to a subpath, and passes every guard; the stage walk visits every registered stage in all three languages.

## Gate A: calibration

Delivers proof that scale and geometry survive Blender → GLB → evaluator → STL → slicer.

- `schemas/rig-0.1.0.json`: bone ids, parents, anatomical frame and axes (§03).
- `evaluateGeometry` in `src/engine/`, the STL writer and the re-import validator.
- One hand-built package from the calibration fixtures; `k9 build` is not required yet.
- Verify or refute every unverified hosting and tooling claim listed in DECISIONS.md O-TOOLS.

### Calibration fixtures

Create a 100 mm cube, a 100 mm bone chain and a mesh with skinning, morphs, translation animation and a nonidentity parent transform in Blender at Unit Scale 1.0. Include a fixture that exercises morph and skinning at the same time. Test two differently sized breeds and verify switching never changes their physical scale. Record the Blender exporter profile and its measured unit behaviour; do not infer that behaviour from settings alone.

| Test | Fixture and measurement | Pass condition |
| --- | --- | --- |
| P0: scale and geometry parity | The calibration fixtures above; GLB load; STL at 1:1 and 1:10 | GLB dimensions are 0.100 m; slicer dimensions are 100 mm and 10 mm within max(0.1%, 0.02 mm) — a pure percentage at 1:10 would demand 0.01 mm, at the limit of slicer display precision; evaluated vertices and bounds match the Blender reference within the `limits.ts` vertex tolerance; orientation is correct; the loader's `__root__` carries no handedness flip. Also measures a representative detail GLB (target triangle count, full morph set, textures): file size with and without compression (Draco does not cover morph targets, meshopt may; unverified), download and parse time on the named devices. Sets the per-breed byte budget and replaces the 700 MB placeholder. |
| P0s: slicer overlap behaviour | Two overlapping closed cubes, one self-intersecting closed shell (a bent tube pushed into itself) and one cube with an internal void; the named slicer; one small print | Records whether the slicer slices overlapping shells and self-intersecting shells as their filled union without repair and without hollow artefacts. The result decides, per slicer profile, whether §07 must union and resolve in the browser or may export overlapping shells. |

## Gate B: two smooth breeds

Base policy per profile (DECISIONS O-OBJECT, O-FDM) and the qualified default print sizes are decided before Gate B starts. The eight-breed list (DECISIONS O-BREEDS) is frozen before Gate B too, so sculpting runs in parallel with Gate B.

**Entry conditions:** the full rig contract (controls, limits, mask precedence, FK/IK ownership and switching) in `schemas/rig-0.x.json`; `k9 build` and `k9 check` working end to end (ASSET-PIPELINE.md).

Delivers Labrador and Dachshund with closed mouths: the guided flow (Breed → Fit → Colour → Collar → Pose → Export) with fit controls, base colour, lighter belly, markings presets and region colours, the flat collar, portable semantic poses, Rotate joints and Drag paws, posed self-intersection handling, the print-method choice, browser export for the resin and FDM profiles, save and reopen, autosave recovery, slicer re-import and physical sample prints.

| Test | Fixture and measurement | Pass condition |
| --- | --- | --- |
| P1: smooth print | Labrador and Dachshund, closed mouth; standing and sitting; browser export; re-import; named slicer; sample resin print | Sitting poses go through the §07 self-intersection path (prevent, detect, resolve; or accept only where P0s allows). No manual mesh repair in the slicer, no unintended components, no detected self-intersections unless P0s permits them, and the physical sample passes documented visual and dimensional inspection. Record orientation, supports, resin, scale and which self-intersection path was used. |
| P1f: FDM print | Labrador standing with a flat collar; FDM profile; named FDM slicer and printer; FDM acceptance coupons (feature, gap, connection) | Slices without repair; the collar prints connected; coupons fix the FDM feature values in `limits.ts`. Separate warning fixtures prove the FDM refusals fire. Relief is calibrated at Gate D and tag text at Gate C, by coupon. |
| P3: portable pose | One saved semantic pose on Labrador and Dachshund, including locked paw contact and a Rotate/Drag edit | JSON round-trip reproduces semantic controls and targets; switching breeds preserves target intent and physical scale; neither solver silently overwrites an explicit edit. |

Also passes T02, T10 and the goldens for every P1 pose.

## Gate C: face and full colour

Jaw, mouth interior, tongue-out poses (with the §05 tongue print checks), Pug and its brachycephalic correctives, and measured artist repair time per breed. Full-colour Mimaki export (colour atlas baked after geometry processing), painting, the rolled collar and name tags with text coupons per profile.

| Test | Fixture and measurement | Pass condition |
| --- | --- | --- |
| P4: full-colour print | A colour test dog (tricolour markings, painted patch, collar and tag) plus a swatch card of the real-coat colours; Mimaki profile; named printer and preparation software | The chosen format (DECISIONS O-MIMAKI) imports without repair with textures attached; markings land where the screen shows them, including across seams and onto collar and remeshed areas; the owner judges the printed swatch card against the screen in daylight and accepts it (one card per material batch); Mimaki feature coupons pass; sets the texture DPI. Runs once here; T13 adds one re-imported colour golden per coat category later. |

## Gate D: short and medium coats

| Test | Fixture and measurement | Pass condition |
| --- | --- | --- |
| P2: coat union and resource use | A small set of medium clumps and a dense-lock stress fixture on both named devices; smooth fixture as baseline; two print scales | Every intended input solid passes preflight; output passes mesh checks and slicer import. Measured on each device: preview frame rate, peak browser and worker memory, export time, cancellation latency, output size and detail loss. Set and approve resource budgets and production triangle caps from these measurements before committing to a coat category. |

Plus physical prints per released coat category (T04).

## Gate E: long, curly and corded coats

Only where the named devices and print process pass the P2 budgets.

## Gate F: breed library

The launch breed set (DECISIONS O-BREEDS) released through the asset pipeline, each passing T13 and T14; optional textured 3MF for slicers beyond Mimaki (T09).

## Prototype matrix

| Breed | Tests | Enters at |
| --- | --- | --- |
| Labrador | Baseline short coat | Gate B |
| Dachshund | Extreme leg/spine proportions | Gate B |
| Pug | Short muzzle, curled tail, brachycephalic correctives | Gate C |
| Golden Retriever | Long coat | Gate E (parked until then) |
| Poodle | Curls | Gate E (parked until then) |
| Komondor | Corded coat | Gate E (parked until then) |

Begin with Labrador and Dachshund, closed mouth, in standing, sitting, lying and raised-paw poses. Mouth-open and tongue-out poses enter at Gate C; running where supported. Do not scale asset production until the rig, schema, smooth-print and resource gates stabilize.
