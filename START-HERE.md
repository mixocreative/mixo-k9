# Start here

**What this is:** mixoK9, a browser editor where a person makes their own dog and exports it for 3D printing.
Contracts are in [TECHNICAL_SPECIFICATION.md](TECHNICAL_SPECIFICATION.md) (§NN), build order in
[BUILD-PLAN.md](BUILD-PLAN.md), reasons in [DECISIONS.md](DECISIONS.md). The code is **part of the way into Gate B**:
the first usable editor for one breed. A breed loads from `breeds/breeds.json`; Fit, Colour, Pose and Export
work; Export runs in a worker and says Printable or Failed; a project saves, opens and autosaves. A dog whose
pose folds it into itself (sit, lie, play bow) is rebuilt as one solid and exports Printable (DECISIONS
D-SELF-2). The Fit step swaps the ears and the tail for catalogue parts, which pose with the dog and are
unioned into the export (D-PARTS-1, D-PARTS-2). What Gate B still lacks is under "The editor: assumptions and debt" below. Gate 0 results:
[calibration/gate-0-report.md](calibration/gate-0-report.md); what the rebuild costs:
[calibration/resolve-report.md](calibration/resolve-report.md). Large files and their next cut:
[SIZE-DEBT.md](SIZE-DEBT.md).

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
npm run test:slow  # every pose at a sample of fit corners, and every part, through the whole export
```

`npm run test:slow` (`tests/slow/`) is not part of `npm test`: each row rebuilds a folded dog, which takes
seconds. `parts-export.slow.ts` exports every ear and tail part on a standing dog, and an erect ear with a
curled tail in every pose. Run it after a change to the export, the poses, the fit or a breed; `npm run deploy` always does.

`npm run walk` needs the browsers once: `npx playwright install chromium webkit`. It serves `dist/` with
`vite preview` and runs `tests/walk/` in four projects: Chromium and WebKit, each at 1280×800 and at 390×844 as a
touch phone. The stage walk presses every key of every shipped stage and counts its checks against
`tests/stage-walk.count.json`; if you add or remove a stage or key, the count changes and you update that file
in the same commit. `tests/walk/editor.spec.ts` is the editor end to end: fit, pose, a real export of a standing
dog and of a sitting one (the rebuild, and the only test that loads the Manifold WASM in a browser), of a dog
with swapped ears and tail, the download, save, reload and open. `tests/walk/pose.spec.ts` poses a dog by hand: drags a
front paw up and turns the head by their handles (a real finger on Chromium's phone), Undo and Redo, a reload,
"Save as my pose", and a Printable STL. It finds a handle by reading `data-handles` of `viewport.pose`.

`npm run guard` ends with `commits-check`, which builds every commit not yet on `origin/main` in a scratch
worktree: slow before a push of many commits, instant after it.

### Before every push

There is no GitHub CI (DECISIONS D-CI-1): these checks run only on this machine, so they are required before every push, in this order:

```sh
npm ci && npm run build && npm test && npm run guard && npm run walk
```

`npm run walk` includes the WebGL probe (`tests/walk/webgl-probe.spec.ts`, or open `?probe=webgl` in any
browser): a Babylon engine renders one frame. It passes locally in headless Chromium (software GL) and WebKit;
this machine is the only check runner (D-CI-1), so that settles it (`calibration/gate-0-report.md`).

## Stages

Declared once in `src/stages/registry.ts` (ids, kinds, gates and the table of allowed moves); that file is the
truth and `src/stages/README.md` is the map. Every move goes through `goTo(stageId, reason)`, which logs one
line: `[stage] fit -> pose  reason=user  kept=none  discarded=none`. Open the app with `?where=1` to see the
current stage id and every `data-ui` name on screen.

| Id | Kind | What the person does |
| --- | --- | --- |
| `boot` | stage | waits; moves on to `breed` |
| `breed` | stage | picks a breed |
| `fit` | stage | sets proportions, ears and tail ("Breed's own" or a catalogue part), shoulder height |
| `coat` | stage | coat settings; exists only for a breed with a procedural coat |
| `colour` / `colour.paint` | stage / mode | coats, patterns / "Paint by hand": the brush |
| `collar` | stage | collar and tag |
| `pose` / `pose.rotate` / `pose.drag` | stage / modes | presets, sliders, the project's own poses / "Rotate joints": turn a joint by its handle / "Drag paws": pull a paw, the head or the body, lock a paw (`src/stages/pose/`) |
| `face` | stage | expression, mouth, tongue |
| `export.setup` | stage | print profile, size, base |
| `export.running` | job state | waits or cancels |
| `export.result` | stage | Printable or Failed; edit or export again |
| `project.open`, `project.recover`, `diagnostics` | dialogs | over the current stage |
| `dev.assetPreview` | stage | development builds only |

`src/stages/Shell.tsx` draws the frame and, in the controls panel, the stage's own panel
(`src/stages/<Name>Panel.tsx`, listed in `Shell.tsx`'s `PANELS`). Built: `breed`, `fit`, `colour` and its
`colour.paint` mode (`src/stages/colour/`), `pose` and its two modes `pose.rotate` and `pose.drag`
(`src/stages/pose/`),
`export.setup`, `export.running`, `export.result` and the `project.open` dialog. Still placeholders: `collar`,
`face`, `project.recover`, `diagnostics`. The 3D viewport under them (`src/render/`) shows the
first breed of `breeds/breeds.json` as soon as it has loaded.

## Module map

One job per module, said in its first line. Folders that exist at Gate 0 (the full plan is spec §11):

| Folder | Holds | Read first |
| --- | --- | --- |
| `src/engine/` | pure code, no React, no Babylon: `resolveDogState.ts` (fit + pose → vertices, the one path preview and export share), `evaluateGeometry.ts` (morphs, skinning), `math3d.ts` | `resolveDogState.ts`, then `limits.ts` (every tolerance and limit) |
| `src/engine/pose/` | `composePose` (pose document → bone turns), `solveSkeleton` (turns → joint matrices), `rigControls` (the four sliders), `layTailOnFloor` (the one thing the floor changes in a pose) | `solveSkeleton.ts` (the frame a turn is written in) |
| `src/engine/fit/` | `applyFit` (slider list from shape keys, values → morph weights), `fitJoints` (the rest joints moved with the fitted skin, D-FIT-JOINTS; and where the viewport's bones go for it), `measureShoulderHeight` | `applyFit.ts` |
| `src/engine/colour/` | the coat, per vertex: `composeCoat` (base and belly → pattern → paint → features; the one function screen and file both call), `stencil` (patterns from catalogue data), `paintLayer` (the paint, its saved form, its move to a new model), `brush`, `castRay`, `pointGrid`, `photoProjection` (the owner's photo: where it sits, a colour from it, the paint it gives the vertices the camera sees) | `composeCoat.ts` |
| `src/engine/parts/` | the swapped ear and tail parts (D-PARTS-2): `fitPart` (a part onto a breed, and its pose), `cutOwnSkin` (the breed's own ear or tail off its skin), `joinParts` (both, for one dog), `socketRing` (a v2 part's root ring seated on its socket, D-PARTS-3) | `joinParts.ts` |
| `src/engine/export/` | scale, STL and 3MF writers, the solid checks, the rebuild of a folded dog as one solid, the label, and `runExportPipeline` that runs them in order | `README.md`, then `runExportPipeline.ts` |
| `src/contracts/` | the types that cross a boundary: `MeshData`, `ExportSnapshot`, the worker protocol (spec §08A) | `exportProtocol.ts` |
| `src/assets/` | `loadBreedPackage` (index, manifest and files, each hash-checked), `readBreedMesh` (GLB → `MeshData`), schema checks | `loadBreedPackage.ts` |
| `src/catalogue/` | loading content; `shippedCatalogue.ts` is the catalogue bundled with the build | `loadCatalogue.ts` |
| `src/state/` | stores and what runs on them: `projectStore` (the dog, changed only by its commands), `breedStore`, `sessionStore`, `paintStore` (how the brush is held, Undo steps), `poseStore` (the selected joint, the pose's Undo steps, the posing commands), `exportJob`, `projectFile`, `autosave`, `startApp`, `chosenParts` (the solids of the parts a project wears) | `projectStore.ts` |
| `src/worker/` | `exportWorker.ts`: one export job off the page's thread | `exportWorker.ts` |
| `src/stages/` | stages, moves, the shell | `README.md`, then `registry.ts` |
| `src/render/` | the Babylon side: the 3D viewport, `syncDog.ts` that keeps its shape the same as the project, `syncCoat.ts` that keeps its colours the same and is the brush, and `syncPose.ts` that is the posing tool (joint handles, drawn by `PoseOverlay.tsx`) | `README.md`, then `renderScene.ts` |
| `src/ui/` | shared components, words, styles | `locale.ts`, `styles/index.css` |
| `schemas/`, `tests/fixtures/` | JSON schemas and one valid fixture each | |
| `catalogue/`, `breeds/` | content as data | their `README.md` |
| `tests/guards/` | the rules that fail the build | `README.md` |
| `tests/walk/` | browser tests | `stage-walk.spec.ts` |
| `tests/slow/` | `npm run test:slow`: whole exports, too slow for `npm test` | `pose-export.slow.ts` |
| `calibration/` | what was measured, and on what | `resolve-report.md` |
| `tools/` | generators (catalogue index, wordmark), deploy, and `tools/k9/`, the breed packager | `README.md` |
| `vendor/` | pinned copies from the skills | `README.md` |

Not there yet: `goldens/`, and the `check` and `release` commands of `tools/k9/` (Gates A to B).

**How a change reaches the screen and the file.** A panel calls a command of `projectStore` (`setFit`,
`applyPreset`, `setControl`, `setBaseColour`, `setPattern`, `setPaint`, `setExportSettings`). `src/render/syncDog.ts` hears the store,
calls `resolveDogState` on the mesh on show and hands the result to the scene. Export freezes the same project
into an `ExportSnapshot`; the worker calls `resolveDogState` on the detail mesh. One function (R17). The screen
shows the preview mesh for the first seconds and then the detail mesh itself, so for most of a session screen
and file are the same vertices.
Swapped parts take the same road: `prepareParts` and `poseParts` (`src/engine/parts/joinParts.ts`) run on the
mesh on show for the screen and on the detail mesh for the file.
Colour takes it too: `src/render/syncCoat.ts` and the worker both call `composeCoat` on the detail mesh, and the
brush writes the paint layer that function reads (DECISIONS D-COLOUR-1, D-COLOUR-2).

## Glossary

One word per thing, the same on screen, in code and in docs. Engine words never reach the screen.

| Screen or doc word | In code | Means |
| --- | --- | --- |
| step | a `stage` listed in `STEP_ORDER` | one stop of the guided flow: Breed, Fit, Coat, Colour, Collar, Pose, Face, Export |
| stage / mode / dialog / job state | `StageKind` | a screen / a tool inside a stage with its own Done / a modal over a stage / a wait |
| move | `Move`, `goTo` | going from one stage to another, with a reason |
| move log | `sessionStore.moves`, `[stage]` lines | the last moves, one line each |
| key | `<button>`, `Key` | anything a person presses |
| primary | `PrimaryKey`, `decidePrimary` | the one main action of a view (red) |
| handle | `data-ui` | the stable name of a part on screen |
| gate (of a stage) | `Gate`, `openGates` | what must be true for a stage to exist. Not a build gate |
| Gate 0, A, B… | BUILD-PLAN | a milestone of the build |
| Rotate joints | `pose.rotate` (FK) | turning one joint by hand |
| Drag paws | `pose.drag` (IK) | pulling a paw, the head or the pelvis to a place |
| handle (on the dog) | `PoseMark`, `data-handles` of `viewport.pose` | a dot on a joint, or the larger mark of a paw, the head or the body, that a press takes hold of. Not a `data-ui` handle |
| hand edit | `pose.edits`, owner `fk` or `ik` | a turn made by hand, kept on top of the preset and sliders |
| locked paw | `pose.contacts`, `lockPaw` | a paw that stays where it stands while the rest moves |
| stop | `RIG_JOINTS[bone].limitDeg`, `atStop` | as far as a joint turns |
| my pose | `project.myPoses` | a pose saved into the project |
| Paint by hand | `colour.paint` | painting the dog's own markings onto the coat with a brush |
| coat, pattern | a `colour` item, a `pattern` item; `Coat`, `CoatPattern`, `Stencil` | the base colour to start from; where further colours go (tan points, merle patches), as data for the stencil generator |
| photo | `ProjectPhoto` (`photos.<view>` in the project) | the owner's own picture of their dog from one side, kept in the project only, laid over the model to compare and to take colour from |
| paint | `PaintLayer` (`colour.paint` in the project) | what the brush has put on the dog: a colour and a coverage per painted vertex of the detail mesh |
| model version | `assetRevision` | which build of a breed a project was saved with |
| Filament (FDM), Resin, Full colour | `printProfile` | how the dog will be printed |
| Printable / Failed | `decideExportLabel`, `SOLID-*` codes | the export is a watertight solid, or not |
| solid check | a field of `ValidationReport` | one of the eight things that decide the label (holes, winding, parts…) |
| rebuilt (at 0.32 mm) | `resolveSelfIntersection`, `rebuiltVoxelMm` | the dog folded into itself, so the export made one solid of it on a grid; detail finer than the grid is gone |
| voxel | `voxelMm`, `SDF_MAX_VOXELS_*` | the spacing of that grid: a share of the dog's size set by the device's budget, not a fixed size |
| warning | `ValidationReport.warnings` | a profile minimum not met; shown beside the label, never changes it |
| part | an `ear` or `tail` catalogue item; `Project.parts`, `setPart` | a swappable ear or tail: a closed solid that replaces the breed's own |
| Breed's own | no entry for that kind in `Project.parts` | the ear or tail sculpted on the breed, not swapped |
| item, kind | `CatalogueItem`, `CatalogueKind` | one piece of content (a pose, a colour…) and which sort it is |
| breed package | `breeds/<id>/<rev12>/` | one built, immutable breed |
| compatible revision | `checkCompatibleRevision` | a new build of a breed that may replace the live one: same triangles, nothing removed, landmarks where they were |
| shape key | `shapeKeys` in the manifest | a morph target of the detail mesh, by its Blender name |
| role | CSS variables in `palette.css` | a colour by its meaning (`--primary`, `--signal`) |
| module (on screen) | `.module` | a plate with the ink edge. A code module is a file |
| guard, `.bad` fixture | `tests/guards/` | a rule that fails the build; the broken example that proves it can fail |
| fit slider | `FitControl`, `listFitControls` | a pair of shape keys, `<id>.min` and `<id>.max`, driven by one value from −1 to 1 |
| pose (preset) | a `pose` catalogue item; `applyPreset` | a body position (Stand, Sit…): one turn per bone, copied into the project when pressed |
| pose slider | a control of `RIG_CONTROLS`; `setControl` | Head turn, Tail, Ears, Jaw: turns a few bones on top of the preset |
| bone turn | `fkDelta`, `PoseDeltas` | a bone's rotation from rest, written in the model's axes (X across, Y up, Z forward), not the bone's own |
| lift | `liftM` | how far the posed dog is moved up or down so its lowest point rests on the floor |
| preview mesh / detail mesh | `preview.glb` / `detail.glb`, both read into `MeshData` | the light copy on screen / the full mesh that is exported |
| snapshot | `ExportSnapshot` | the project frozen at the moment Export is pressed, as the worker gets it |
| project | `Project`, `projectStore`; the file is `writeProjectFile` | every choice about one dog; never its geometry |

## State map

The stores that exist. The full table of who will own what (history, preferences) is spec §11 "State
ownership"; add a row here when a store is built.

| State | Owner | Persists | Resets |
| --- | --- | --- | --- |
| current stage, open dialog | `sessionStore`, written only by `goTo` | no | page load |
| move log | `sessionStore` | no | page load; keeps the last `MOVE_LOG_MAX` |
| open gates | `sessionStore` | no | page load (nothing opens `proceduralCoat` yet: no breed has such a coat) |
| breed and its revisions, fit, parts, colour, the owner's photos, pose, export settings | `projectStore`, written only by its commands | the project file (Save); autosave in `localStorage` (`mixok9-autosave-v1`) after every change | New, Open |
| the breed list, the loaded package, its preview mesh and (a few seconds later) its detail mesh | `breedStore` | no (the browser's HTTP cache keeps the files) | page load; replaced when another breed loads |
| which photo is laid over the dog, and whether the next press picks a colour or a neutral spot from it | `sessionStore` (`photoView`, `photoTool`) | no | page load; leaving the step |
| how the brush is held (tool, colour, size, both sides), the recent colours, the Undo and Redo steps of strokes | `paintStore` | no | page load; the steps also when paint arrives from elsewhere (Open, New) |
| the selected joint, the handles on show, the joint at its stop, places out of reach, whether the hand pose stands, the Undo and Redo steps of the pose | `poseStore` | no | page load; the selection on leaving the mode; the steps when another project arrives (Open, New) |
| the solids of the parts a project wears | `chosenParts` (a cache by `id@version`) | no | page load |
| export job: phase, progress, the last result and its file | `exportJob` | no | the next export; Cancel drops the job and keeps the last result |
| "autosave failed" notice | `sessionStore.autosaveFailed` | no | the next autosave that succeeds |
| camera view, the dog on show | the `Viewport` of `src/render/renderScene.ts`, outside React | no | page load; not by a stage move |

## Recipes

Each names every file the change touches. Finish with the "Before every push" line.

**Add a stage (or mode, dialog)**
1. `src/stages/registry.ts`: the entry in `STAGES` (id in screen words, kind, title key, owner, gate), its place
   in `STEP_ORDER` if it is a step, and its moves in `buildMoves`.
2. `src/ui/locale.ts`: its title string (the registry does not compile without it).
3. `src/stages/handles.ts`: `decidePrimary`, only if its main action is not Export or Done.
4. Once it has code of its own: `src/stages/<id>/` with a README (what the person does, ways in, ways out and
   what each does to their work), the `owner` in the registry pointing at it, and `Shell.tsx` drawing it.
5. `src/stages/registry.test.ts`: the id list.
6. `tests/stage-walk.count.json`: run `npm run walk`, read the new count from the failure, put it in.
7. The stage table above.

**Add a control**
1. The stage's view: a `Key` (or a shared component from `src/ui/`) with `data-ui="<stageId>.<part>"`, a new
   name that was never used before.
2. `src/ui/locale.ts`: its word.
3. If it moves to another stage, it is a move: `buildMoves` in `registry.ts`; `handles.ts` then names its key
   and `Shell.tsx` draws it with no further change.
4. If it changes the dog: a command in `src/state/projectStore.ts` (spec §08A), never a direct store write.
   If the choice must survive Save, also `src/state/projectFile.ts` (both directions) and its test.
5. `tests/stage-walk.count.json` if the walk now presses one more key.

**Add a string**
1. `src/ui/locale.ts`: the key and the English text in `en` (and in the `zh-Hant` and `ja` catalogs once they
   ship). Screen words only; add a new word to the glossary.
2. The view: `t('the.key')`. No sentence in a view file.

**Add a breed** (from Gate A2; ASSET-PIPELINE.md has the authoring side)
1. `npm run package:breed -- <export folder> --id <id> --title <name>` writes `breeds/<id>/<rev12>/` and the
   breed's entry in `breeds/breeds.json` (`tools/README.md`). No code changes and no other breed changes; if a
   code change seems needed, the content is naming itself in `src/`.
2. Goldens for it in `goldens/<id>/` (from Gate A).
3. `npm test` and `npm run guard` must still pass: they re-hash the package, check it against the schemas and
   keep `breeds/` under the budget.
For the test breed: edit `breeds/_fixture/<rev12>/manifest.json`, then rename the folder to the first 12 hex
characters of the file's sha256 (`tests/unit/catalogue-extension.test.ts` prints the mismatch).

**Add a catalogue item:** one file, `catalogue/<kind folder>/<id>/<version>.json` (`catalogue/README.md`). A
pose, a coat colour, an ear or a tail part appears in its step with no code change; `npm test` evaluates every
pose on every breed, and `npm run test:slow` exports every part on every breed. A part is written by
`blender/parts/make_parts.py` and a pose by `blender/poses/make_poses.py` (`blender/poses/README.md`), not by
hand (`catalogue/README.md`).

**Add a fit slider:** nothing in `src/`. Package a breed whose GLB has the shape keys `fit.<name>.min` and
`fit.<name>.max` (`listFitControls` finds the pair); add its word to `src/ui/locale.ts` as
`fitControl.fit.<name>`, or the slider shows its id.

**Add a pose slider:** `src/engine/pose/rigControls.ts` (the bones, the axis, the full turn), its word in
`src/ui/locale.ts` as `control.<id>`, a case in `src/engine/pose/pose.test.ts`.

**Add a schema:** `schemas/<name>.schema.json` and one valid `tests/fixtures/<name>/ok.json`.

**Add a guard:** `tests/guards/<name>.mjs`, its `tests/guards/<name>.bad/`, a line in `guards.mjs`, a row in
`tests/guards/README.md`.

**Change a tolerance or limit:** `src/engine/limits.ts` only, in a commit that says why.

**Update a file copied from a skill:** `vendor/README.md`.

## Known rough edges

- `vendor/human-code/commits-check.mjs`, run bare on Windows, empties `node_modules` (`tests/guards/README.md`
  has the cause and the wrapper that prevents it). The fix belongs in the human-code skill; then re-pin.
- `validateSchema.ts` uses ajv's runtime compile, which a strict Content-Security-Policy blocks. Next step:
  ajv standalone validators, when the site first sets a CSP.
- The narrow layout's sheet is as tall as its rows, up to `--sheet-max` of the screen, and scrolls; it should
  drag taller (spec §04A). Next step: when a step's controls need more than a scroll.
- The wordmark's aspect ratio is written twice (the SVG's viewBox and `shell.css`). Nothing checks they match.
- Fonts ship as woff2 with a woff fallback that no target browser needs. Next step: drop the woff copies if the
  size ever matters.
- The stage walk takes about half a minute per browser and grows with the square of the step count.
  Next step if it passes two minutes: walk each step-to-step move once instead of from every step.

## The editor: assumptions and debt

The first wiring of Gate B. Each is a choice to confirm or change, or a piece not built, with its next step.

1. **A folded dog is rebuilt, and loses detail (DECISIONS D-SELF-2).** Sit, Lie down and Play bow fold the skin
   into itself (thigh into belly, the knee, hock and elbow creases). The export detects it and rebuilds the
   whole body as one solid on a voxel grid (`src/engine/export/resolveSelfIntersection.ts`); the result says
   "Rebuilt at 0.32 mm". Measured on this desktop, sitting: 14.6 s and 784 MB peak at 100 mm (voxel 0.40 mm,
   444 000 triangles, a 22 MB STL), 16.0 s at 200 mm (voxel 0.80 mm); standing 0.8 s and exact
   (`calibration/resolve-report.md`). Open, each with its next step:
   - The voxel is a share of the dog (about 1/270 of its longest side), so a larger print is not a finer one.
     Next step: raise `SDF_MAX_VOXELS_DESKTOP` when a print shows the detail is short, and pay in memory.
   - The phone budget (`SDF_MAX_VOXELS_PHONE`) is a guess and a phone is told by its user agent
     (`src/worker/exportWorker.ts`). Not run on a phone. Next step: BUILD-PLAN P5.
   - No memory estimate before the rebuild (spec §07 "Failure handling"): a device that cannot hold it crashes
     the worker and the result says the export stopped on an error.
   - The rebuilt file is four times the triangles of the detail mesh. Welding them down pushed sheets through
     each other (the report says how); a safe decimation is not built.
   - The height can come out under the target by part of a voxel (lie: 99.6 mm for 100) because the scale is
     not fixed again after the rebuild.
   - A rebuilt dog has new vertices: its colour is carried over by nearest point on the posed body
     (`transferColour.ts`), so a marking's edge is as sharp as the rebuilt mesh there, not as the detail mesh.
   - Nobody has looked at a rebuilt dog in a slicer or printed one (BUILD-PLAN P1).
2. **The draft Labrador's Build slider passes through itself at rest** at −1 and from about +0.5, and Head turn
   can at its ends. Those exports are now rebuilt and Printable like a folded pose, at the same loss of detail.
   It is still the asset's to fix (spec §04B: "ranges are authored so every fit corner passes"). `npm run
   test:slow` exports every pose at the default fit, at both all-slider ends and at two single-slider corners
   (dealt out in turn so every slider end is in at least one pose; not the full grid); the pose sliders'
   ends are not in it. Leg, body
   and muzzle length pass untouched across their range (measured on revision `3d90529271eb`).
3. **A bone turn is written in model axes at rest** (`solveSkeleton.ts`), so one preset means the same on every
   breed whatever roll its bones have. The spec says "rest-relative quaternion delta" without naming the frame.
   Presets are bone turns, not the spec's portable intent (contacts, IK): a short-legged breed sits with the
   Labrador's angles.
4. **Paw contact is one number**: the posed dog is moved up or down until its lowest vertex is on the floor
   (`resolveDogState.ts`). No IK, no per-paw contact, no pelvis solve. One exception: a tail the pose drove
   under the rest of the dog is first swung up to lie on that floor (`pose/layTailOnFloor.ts`), or a breed
   whose tail hangs at rest sat on its tail tip. The posing handles do not know of that swing yet.
5. **Fit moves the joints by measurement, not by authored offsets** (D-FIT-JOINTS, `fit/fitJoints.ts`).
   Packages carry no per-morph joint offsets, so each joint goes with the skin its bone shares with its
   parent's, and inverse binds are recomputed from that in every resolved state. A long-legged dog bends at
   its own knee. Not done: a joint whose bone shares no skin goes with its parent; the BREED's rest joints are
   not corrected (a draft breed fitted from the master cage still has joints off its skin at the default
   fit); the pose tools on the preview mesh and the dog shown from the detail mesh measure their joints on
   different vertices, a millimetre apart. Shoulder height is measured on the skin and shown; the
   shoulder-height control is not built.
6. **The belly is read from brightness**: packages ship no `belly` region mask, so `mixCoatColour.ts` takes
   the vertices brighter than the coat as belly and the darker ones as fixed features.
   **Colour is per vertex of the detail mesh** (the package has no UVs or textures yet), paint included
   (D-COLOUR-2). So the smallest mark is one vertex and its edges. Measured on the Labrador draft
   (51 685 vertices): edges are 3 mm on the head and paws (median; 9 in 10 under 5 mm) and 6 mm on the trunk
   (9 in 10 under 13 mm), life size. An eyebrow dot or one toe holds; a crisp 5 mm star on the chest does not,
   it comes out as a soft 1 to 2 cm blot. The cure is a denser detail mesh or a colour texture (spec §05), not
   a smaller brush. Region colours ("tap an area"), eye and nose colours are not built.
   Paint is not undone by anything but the Paint mode's own Undo, and that is lost on reload.
7. **The pose sliders' table lives in code** (`rigControls.ts`) and the two look numbers in `limits.ts`; the
   spec puts them in `rig-<ver>.json` and `look-<ver>.json`, which are still vocabulary stubs.
8. **The print profile changes nothing in the file yet.** It is chosen, saved and shown; no profile warning
   exists and FDM detail is not reduced. Full colour does change the file: a 3MF or GLB carries the coat as a
   colour per vertex (`src/engine/export/README.md` says which software reads it; no print service has been
   tried, O-MIMAKI).
   No coat, collar, base, hollowing or union: one body, one solid.
9. **3MF is not re-imported**: it is written from the welded mesh the STL check passed (no 3MF reader).
   Manifold runs in the export worker only for the rebuild (item 1); the worker tells it where Vite serves
   `manifold.wasm` (600 kB, fetched on the first folded export). `checkManifoldStatus.ts` stays a second
   opinion for the tests.
10. **Autosave is `localStorage`, one slot, restored without asking** (spec §08: IndexedDB by project id, a
    Restore or Discard dialog). "Start a new dog" in the Open dialog is the discard. `decideProjectLoad` is not
    built: an opened project goes onto the breed's live revision with no notice, and only a missing breed id is
    refused. No undo (R14). The page always starts on the Breed step.
11. **The detail mesh is fetched for every export** and hash-checked; the browser's HTTP cache answers after the
    first. Cache Storage by `assetRevision` (spec §01) is not built. No memory guard before the heavy steps.
12. **The catalogue is bundled, breeds are fetched.** Items are a few hundred bytes; `vite.config.ts` copies
    `breeds/` into `dist/` and serves it on the dev server.
13. **The first load grew** to about 470 kB (140 kB gzipped): ajv and the GLB reader arrive with the shell.
    Next step: load `breedStore`'s reader on demand, and ajv standalone validators (also the CSP item above).
14. **Presets are listed in catalogue order** (by id, so Lie down comes before Stand); the schema has no order
    field. **The default print size is a body height of 80 mm**, standing in for O-SIZE's "80 mm shoulder height".
15. **On a phone the dog is drawn in the part of the view the sheet leaves free** (`setCoveredBottom`); the
    canvas itself still fills everything under the header.

## Ear and tail parts: assumptions and debt

How a part is put on a dog is DECISIONS D-PARTS-2; the code is `src/engine/parts/`. Each is a choice to confirm
or change, or a piece not built, with its next step.

1. **The breed's own ear or tail is found by skin weights**, not by the `region.ear-own.*` and
   `region.tail-own` masks a part's `hides` names: no package ships them (`regions` is empty, a GLB carries no
   vertex group but the bones'). Next step: when a package carries the masks, read them in `findOwnSkin`.
2. **A dog with a part is always rebuilt**, standing too: 5 to 7 s on the phone budget and about 20 s on the
   desktop's for the draft Labrador, and it loses detail finer than the voxel like any rebuilt dog (item 1 of
   the editor's list). Next step: an exact union for a dog that does not otherwise fold, if the wait matters.
3. **The cut is capped with a flat fan**, whether or not the part's collar covers it. A part smaller than the
   hole would leave the cap showing as a flat patch. Nothing measures the cover; look at each new part on each
   new breed.
4. **A part is sized by chain length joint to joint**, without the last bone's own length (a GLB has no bone
   tails), so `lengthReferenceM` is not read. On the first draft Labrador an ear came out about a tenth larger
   than in `blender/parts/renders/`.
5. **Fit moves a part but does not resize it**: it is carried by the average shift of the skin it replaces
   and turned by the fitted skeleton's bones (item 5 of the editor's list); its own chain is not fitted.
   **A part roots on the hole, not on the joint** (`findRootAnchor`): the middle of the rim its own skin
   leaves, as deep as the breed's joint is but never outside the hole or more than a rim radius in. The draft
   breeds' ear and tail joints float off their skin (a greyhound's tail root by 8 cm), and a part rooted there
   was a second piece. `npm run test:slow` exports a dog with
   parts at the default fit and with every slider at each end, not at each slider's end alone.
6. **The print scale ignores the parts** (D-SCALE-1): an 80 mm dog with erect ears is about 92 mm tall.
7. **A part has no coat of its own**: on screen and in the file each of its vertices takes the colour of the
   body nearest it (the ear or tail it replaced, where that was). It cannot be painted, and the breed's own ear
   under it cannot either. To paint a swapped ear, parts need their own paint layer, stored by part
   `id@version` and side, hit-tested with the body and passed to the export as a second colour source.
8. **The parts' `zh-Hant` and `ja` names live in the catalogue files and were added by hand**;
   `make_parts.py` writes only `en`, so its next export drops them (`catalogue/README.md`).
9. **The Pose sliders' ends with a part are not exported by any test** (Tail at 1 with a curled tail can
   push the tail into the back; the rebuild unions that too, but no test says so).

## Colour: assumptions and debt

1. **The patterns were placed on the Labrador.** A `near` mark (white chest, tan eyebrows, the chest spots of
   tan points) is aimed from a bone by an offset in body heights and lands on the nearest skin, so it always
   marks the dog; on a breed of other proportions it can land in the wrong place (seen 2026-12-14: the white
   chest of the Shih Tzu draft lands behind its neck). `tests/unit/breed-evaluation.test.ts` checks only that
   every layer marks some of the dog. To cure: look at each pattern on each breed, then either anchor marks to
   skin-weight regions (`bones` masks) instead of offsets, or let a breed's manifest carry its own offsets.
2. **Colour is per vertex of the detail mesh**: the smallest mark is one vertex (DECISIONS D-COLOUR-2).
3. **A photo is aligned by sliders only** and projected as it is, background included (spec §04B "Photos of the
   owner's dog", "Not built").

## Export engine: assumptions and debt

Built ahead of Gate A's fixtures (`src/engine/export/`). Each is a choice to confirm or change.

1. **Height is Y, length is Z, width is X** (`scale.ts`), from the glTF frame of spec §03: up +Y, forward +Z.
   The spec names the three dimensions but not their axes.
2. **`validateGeometry(mesh, intendedParts)` takes no print profile yet** (BUILD-PLAN writes
   `validateGeometry(geometry, profile)`): no profile check exists until coupons set minimums, so `warnings` is
   always empty. The profile arrives with the first check that reads it.
3. **A part is a connected piece of surface.** A cavity inside a hollowed print would count as a second part;
   the hollowing step (DECISIONS O-OBJECT) must settle that.
4. **Self-intersection is counted now** (BUILD-PLAN puts it at Gate B) with two shortcuts written in
   `countSelfIntersections.ts`: triangles that share a vertex are skipped, and the search sweeps one axis. A
   sphere of 300 000 triangles validates in about 3 s on this machine; the draft Labrador (112 000 triangles)
   evaluates and validates in about 1 s in Node.
5. **Manifold is a second opinion, not the label** (`checkManifoldStatus.ts`): it is async and says nothing
   about self-intersection or part count. Only the tests call it. The rebuild of a folded dog uses Manifold's
   `levelSet` and is checked like any other file afterwards: Manifold's word is never the label.
6. **Not checked outside the tests:** no STL or 3MF from this code has been opened in a slicer (that is P0's
   other half), and there is no 3MF reader, so only STL is re-imported.
7. **A malformed mesh throws** (`RangeError`: an index past the last vertex, a cut STL) rather than Failing:
   it is a bug in the pipeline, not a property of the dog.

## k9 package: assumptions and debt

`tools/k9/` (`tools/README.md`). Each is a choice to confirm or change.

1. **`k9 package` writes straight into `breeds/` and sets `live`**, where ASSET-PIPELINE has it write to `out/`
   and leave `breeds/` to `k9 release`. So it also runs the compatible-revision rule. `k9 release`, with the
   approval fields, is not built; `breeds-index.schema.json` no longer requires `minAppVersion`, `approvedBy`
   and `approvedOn`.
2. **The tool is TypeScript run by Node's type stripping** (spec §08 says TypeScript; the other tools are
   `.mjs`). It needs `REVISION_DRIFT_TOL_M` and the budget from `src/engine/limits.ts`, so Node has to read a
   `.ts` file whichever way the tool is written. `tsconfig.json` allows `.ts` import extensions for this.
3. **Manifest fields added to the 0.1.0 stub, all optional:** `boneCount`, `shapeKeys`, `files[].bytes`, and
   `landmarks` typed as id to `[x, y, z]`. The index gained `title` and `variantOf`.
4. **`boneMap` is the identity** (rig id to the same node name): the K9 panel names bones by rig id.
5. **`regions` come from files named `region-<id>.<ext>`**; nothing reads a mask inside the GLB yet. Fit
   controls, shapes, traits, colours and the breed's default ear and tail (`defaultParts`: `{ "ear": "ear-erect",
   "tail": "tail-curled" }`, catalogue ids; the app starts a new dog of the breed with them and "Breed's own"
   stays selectable) come only from an optional `breed.json` beside the GLB. The K9 panel does not write one;
   `blender/make_breed.py` writes `defaultParts` there.
6. **`landmarks.json` is `{"<id>": [x, y, z]}`, metres, in the GLB's frame (Y up)**, and the rest-bounds check
   is "every landmark inside the mesh's bounding box, within `FIT_JOINT_TOL_M`". The spec names the file but
   not its shape.
7. **The compatible-revision rule compares manifest landmarks**, standing in for golden landmarks until goldens
   exist, and also refuses a removed shape key, which the spec's list (controls, shapes, regions) does not name.
8. **`rigVersion` and `lookVersion` are the newest `schemas/rig-*.json` and `look-*.json`**; the default
   licence is "All rights reserved" unless `--licence` or `breed.json` says otherwise.

Debt:
- The preview LOD is built with `-noq` (plain float positions, no meshopt compression), because
  `@gltf-transform/core` alone cannot read gltfpack's quantised output back to check it. Next step: add
  `@gltf-transform/extensions`, drop `-noq`, add `-cc`; measure at Gate A2 (O-MESH).
- That the LOD's vertices are a subset of the detail mesh's (D-STACK-6) is not checked, only that joints and
  shape keys survive and (in the test) that triangles drop. `PREVIEW_TRIANGLE_RATIO` (0.25) is a guess.
- `K9_PACKAGE_ROOT`, `k9 check`, `k9 release` and deleting the revision before `previous` are not built.
- The Blender version of a build is not checked (`pins.json` does not exist in this repo).
- ajv is loaded three ways: `src/assets/validateSchema.ts` (Vite glob), `tests/guards/schema-check.mjs` and
  `tools/k9/package.ts` (both read `schemas/`). Next step: one Node loader, when a third Node consumer appears.

## The look

Industrial, minimal, light only (D-UI-1), from the mixo-app-style skill. `src/ui/styles/index.css` is the one
entry and states the load order. `tokens.css` and `base.css` are pinned copies; `palette.css` is the only file
with colour values; `industrial.css` is k9's own (the skill ships none) and says what is deliberately left out.
`public/wordmark.svg` is generated: `npm run gen:wordmark` (owner's machine: Python, fonttools, the skill folder).

## Deploy

The site is built for the subpath `/mixo-k9/` (Vite `base`), for `https://mixocreative.github.io/mixo-k9/`.

- **Live.** The repo is public and Pages serves the `gh-pages` branch (owner, 2026-12-14). No GitHub Actions
  (D-CI-1). To publish: commit, then `npm run deploy` (`tools/deploy.mjs`), which refuses a dirty tree, runs
  build, test, test:slow, guard and walk, and force-pushes `dist/` to `gh-pages`. A failing check means nothing is pushed.
  `gh-pages` keeps no history; the deploy commit names the `main` commit it was built from.
- Check the subpath build locally before pushing: `npm run build && npm run preview`, open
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
| manifold-3d | 4.0.0 | `levelSet`: the rebuild of a folded dog, in the export worker |
| glTF-Transform (`@gltf-transform/core`) | 4.5.1 | `k9 package`: reading the GLB |
| gltfpack | 1.3.0 | `k9 package`: the preview LOD |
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
13. **Not built, because they are features of later gates:** the header's New, Open, Save and language menu
    (Save is a key in every stage's controls; Open and New are in the `project.open` dialog); the "Print with"
    readout; view keys; dragging the narrow sheet taller; `restore` and `capability` moves.
14. **English only, and no language detection yet.** `src/ui/locale.ts` has the three-language structure
    (`t(key, locale)` falls back to English) and re-exports the skill's rule, but nothing calls `loadLocale`
    until the language menu and the zh-Hant and ja catalogs ship: `<html lang>` stays `en`.
15. **Catalogue versions are whole numbers** (`catalogue/poses/<id>/1.json`), matching the spec's `sit@1`
    references. `catalogue/index.json` is generated before dev, build and test and is **not committed**.
16. **`schemas/rig-0.1.0.json` and `look-0.1.0.json` are vocabularies written as JSON Schema `$defs`** (bone,
    chain, control, capability; fit control, shape, region ids), plain strings for now; the other schemas point
    at them. Every stub pins `schemaVersion` to `0.1.0`.
17. **`breeds/_fixture/` is a manifest only** (no mesh until Gate A2 has an exporter) and **is not listed in
    `breeds/breeds.json`**; tests reach the fixture by path. The one listed breed is `labrador-placeholder`, a
    draft low-poly cage exported as its subdivided surface, not approved (`breeds/README.md`).
18. **`loadCatalogue` takes the index and a reader**, so the browser's bundled catalogue
    (`src/catalogue/shippedCatalogue.ts`) and the tests' files on disk go through the same checks.
19. **The walk's count must match exactly**, not only "not drop": a higher count also fails, with a message
    saying to update `tests/stage-walk.count.json`. Presses made only to get to a stage are counted too.
20. **The narrow size runs as a touch phone** (`hasTouch`, `isMobile`), so `(pointer: coarse)` matches and the
    44 px check runs; the wide size has a fine pointer and hovers each key before measuring contrast.
21. **The WebGL probe is a mode of the app page** (`?probe=webgl` draws one Babylon frame instead of the app),
    not a second HTML entry. Babylon loads only then, as its own chunk; Vite's "larger than 500 kB" warning
    at build is that chunk.
22. **A fixture is matched to its schema by folder name**: `tests/fixtures/<name>/*.json` against
   `schemas/<name>.schema.json`.
