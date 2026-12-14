# mixo-k9: Technical architecture and requirements

Version 0.12 | 2026-12-13 | Normative: this file says what the product must do and the contracts code must meet.

| Document | Holds |
| --- | --- |
| TECHNICAL_SPECIFICATION.md (this file) | Requirements, contracts, UI and code-organisation rules, risks, acceptance tests |
| [BUILD-PLAN.md](BUILD-PLAN.md) | Gates in order, each with deliverables, pass thresholds, the environment table and the toolchain |
| [ASSET-PIPELINE.md](ASSET-PIPELINE.md) | Blender authoring and the asset iteration loop (moves to the asset repo when it exists) |
| [DECISIONS.md](DECISIONS.md) | Decided entries with reasons and rejected options, recommendations awaiting the owner, open decisions with due gate and default, history |

**Binding words.** "Must", "never" and plain imperatives are binding. "Candidate", "consider" and "proposed" mark options that a gate or a DECISIONS entry settles. **Numbers** that code uses live in `src/engine/limits.ts` and `schemas/`; a number in this file is a starting guess unless it says otherwise, and the code's value wins.

Contents: 00 Overview · 01 Architecture (with Extension points) · 02 Asset production · 03 Rig · 03A Scale · 04 Poses · 04A Editor UI · 04B Making it your dog · 05 Face and textures · 06 Coat · 07 Export · 08 Data contracts · 08A Runtime contracts · 09 Verification · 10 Risks · 11 Code organisation · References

## 00 / Overview

### Problem

A dog owner wants a printed sculpture of their own dog. Commissioning one is slow and expensive; generic dog models do not look like their dog. mixo-k9 lets them re-create their dog in a browser on a phone or computer — nearest breed, adjusted to fit, coloured, collared, posed — and download a file that prints correctly on their resin or FDM printer or as a full-colour Mimaki print (DECISIONS D-OUTPUT-1). The app never prints or orders anything; it ends at a downloaded file.

### Summary

The owner (the person who runs mixo-k9) authors each breed once in Blender; a scripted pipeline turns it into a breed package. In the browser, the user (the dog owner) picks a breed, adjusts fit, colour, collar and pose through a guided flow where every step has a good default, then exports. Export rebuilds the posed dog as one closed solid at print size, labels it **Printable** only if the file is a watertight, manifold solid (D-LABEL-1), and lists the chosen profile's warnings (thin features, small text) beside the label. Breed anatomy, pose, colour, coat and manufacturing geometry are separate modules. Everything in the requirements table ships at launch (D-SCOPE-2), and every bone any feature needs is in the rig from the first breed (D-RIG-2).

### Terms

| Term | Meaning |
| --- | --- |
| Owner / user | The owner runs mixo-k9 and authors breeds; the user is anyone using the app to make their dog. |
| Breed package | One breed's built files (mesh, manifest, textures), immutable once released (§08). |
| Authored rest / fitted rest | The breed as sculpted / the same breed after the user's fit choices are applied (§04B). Both are before any pose. |
| Step / stage | Step is the screen word (Breed, Fit, Colour…); stage is the code word in the §11 registry. A step is one or more stages. |
| Print profile | Resin, FDM or Full colour: sets detail, checks and file format (§07). On screen: "Print with". |
| Slicer | The user's own program that turns the downloaded file into printer instructions. mixo-k9 never assumes which one. |
| Watertight manifold | A closed surface with no holes, every edge shared by exactly two faces, consistent outward winding and no self-intersections: a valid solid. The definition of Printable. |
| Union | Merging overlapping closed solids into one solid (Manifold). |
| SDF remesh | Rebuilding a surface from a voxel grid; repairs a surface that passes through itself. |
| LOD | A lighter copy of the mesh for the on-screen preview. |
| GLB | Binary glTF, the 3D file format of breed packages. |
| FK / IK | Rotating joints one by one ("Rotate joints") / dragging a paw and letting the leg follow ("Drag paws"). |
| Golden | A stored reference result for one breed and pose; re-blessing replaces it on purpose. |
| Gate / P-test | A build milestone / a one-time physical or measured test inside a gate (BUILD-PLAN). |
| Coupon | A small printed test piece that sets one minimum (feature, gap, text). |

### Product requirements

All requirements live in this table, and all ship at launch (D-SCOPE-2); sections refer back by ID.

| ID | Requirement | Elaborated in | Tests |
| --- | --- | --- | --- |
| R01 | Switch breeds without losing pose intent; physical size stays real. | §03, §04B | T01 |
| R02 | Pose presets, semantic sliders (head turn, tail, ears, jaw), Rotate joints and Drag paws; portable user poses. | §04 | T02 |
| R03 | Coat is printable geometry: sculpted silhouettes and procedural short, medium, long, curly and corded coats. | §06 | T04 |
| R04 | Export the posed dog at a ratio or target size in the profile's format (STL, 3MF, textured bundle), as a download. | §07 | T05 |
| R05 | Fully client-side, static GitHub Pages deployment, no backend. | §01 | T06 |
| R06 | Minimise manual rigging and texturing work while keeping the owner's approval. | §02 | T03 |
| R07 | Each breed owns its mesh, weights and rest transforms; breeds share semantic bone ids, and every breed carries the full rig (D-RIG-2). | §03 | T01 |
| R08 | Versioned, layered pose presets with channel masks and a fixed composition order. | §04 | T02 |
| R09 | Open mouth, teeth and tongue that export as intended solids. | §05 | T13 |
| R10 | Each breed ships UVs, region masks, a rest-position map and fixed-feature colours. | §05 | T10 |
| R11 | Coat is a replaceable module; output is real relief or solid locks, never shader-only fur. | §06 | T04 |
| R12 | Printable only when the exported file is a watertight manifold solid; otherwise Failed with the reason and fixes. Profile minimums are warnings. | §07 | T05 |
| R13 | Save to a downloaded file, reopen it, autosave with crash recovery. | §08 | T08 |
| R14 | Undo and redo every committed edit, including breed switches. | §08A | T02 |
| R15 | English, Traditional Chinese (zh-Hant) and Japanese. | §04A | T09 |
| R16 | Chrome on desktop and Android, current and previous major; every phone, which on iPhone means WebKit (D-PLATFORM-1). Edit and export work on the named phones. | §01, §04A, §07 | T06 |
| R17 | Preview and export evaluate the same geometry; the plain-TypeScript evaluator is the reference. | §01 | T07 |
| R18 | The UI follows mixo-app-style; the code follows human-code. | §04A, §11 | T09 |
| R19 | Three print profiles — resin, FDM, full-colour Mimaki — each with its own minimums, detail and formats. | §07 | T10 |
| R20 | About 22 base breeds as shape archetypes (O-BREEDS), plus fit controls and swappable ear and tail parts, so a mixed-breed dog is built from its nearest base (D-PARTS-1). | §04B | T11 |
| R21 | The owner paints the dog to match their own (D-COLOUR-1): a coat with lighter belly and a pattern as optional starting points, then free painting with a brush; what is painted is what a full-colour file holds. Later: region colours, eye and nose colour. | §04B | T10, T11 |
| R22 | Collars none, flat, rolled with colour and an optional tag; they fit the neck and follow the pose. | §04B | T12 |
| R23 | Guided flow: every step has a default, and every default dog exports Printable with no profile warnings at the qualified size (DECISIONS O-SIZE) on every profile. Finer controls sit under More. | §04A | T09, T11 |
| R24 | Adding an item — breed, breed variant, pose, colour, markings preset, pattern or collar — or changing one by a new version or a new id, touches only that item's own files and breaks no other breed, item or saved project (D-MOD-1). A change that cannot be made that way is a new id, never an edit in place. | §01 | T14 |

### Non-goals

- Printing, ordering or sending files anywhere. The product ends at a download (D-OUTPUT-1).
- Animation. Poses are static.
- Accounts, cloud storage or any backend.
- Guaranteed printing. Printable means a valid solid; orientation, supports and the print are the user's process.
- Breeds made in the browser, free sculpting, or a dog built from a photo. A photo can sit beside the viewport as a reference only.
- User-made accessories or meshes.
- Browsers other than Chrome on desktop (they may work; they are not tested).

### Status and evidence

Proposed architecture; nothing is implemented. No benchmark, slicer round-trip or print has been done. Budgets and examples are proposals until their gates pass. A feature is accepted only when its asset, pose, export and physical-scale contracts pass together.

## 01 / System architecture

Breed package → loader → pose state → fit and retargeting → preview → export worker → print checks → download.

### Stack

Blender 5.2.0 LTS for authoring (D-BLENDER-1); Vite + React + TypeScript for the app; Babylon.js for the viewport; Manifold wasm for Booleans and the SDF resolve; glTF-Transform and gltfpack for packages; single-threaded wasm in Web Workers for export. Reasons and rejected options: DECISIONS D-STACK-1 to -6. Exact versions: BUILD-PLAN Toolchain.

### Module boundaries

AssetRegistry → RigAdapter → PoseComposer → ConstraintSolver → RenderAdapter. CoatEngine and the collar generator consume evaluated body geometry. PrintPipeline consumes an immutable snapshot and never mutates the editor. The UI talks to the store only through typed commands (§08A); the scene lives outside React's render loop.

### Extension points (R24, D-MOD-1)

The product grows by adding content, so content is data in its own files, and each kind has one way in:

| Content | Lives in | Adding one means | Never touches |
| --- | --- | --- | --- |
| Breed | its package `breeds/<id>/<rev12>/` + its `breeds.json` entry | releasing a package (ASSET-PIPELINE) | code, other breeds |
| Breed variant (another coat, a show cut) | its own package id with `variantOf: <id>` | releasing a package | the breed it varies |
| Ear or tail part (D-PARTS-1) | `catalogue/ears/<id>/<version>.json` + its solid `catalogue/ears/<id>/<version>.glb` (tails likewise) | two files | code, breeds |
| Pose, tail, ear or expression preset | `catalogue/poses/<id>/<version>.json` | one file | code, breeds |
| Coat colour swatch | `catalogue/colours/<id>/<version>.json` | one file | code, breeds |
| Markings preset | `catalogue/markings/<id>/<version>.json` (slots and region → slot table) | one file | code, breeds |
| Pattern (spots, merle…) | generator `src/engine/patterns/<id>/<version>.ts` + `catalogue/patterns/<id>/<version>.json`; old generator versions stay | engine extension: one new code file + one data file | other generators, older versions of this one |
| Collar or tag type | recipe `src/engine/collars/<recipe>.ts` + `catalogue/collars/<id>/<version>.json`; a new size or colour of an existing recipe is data only | data addition (a new shape is an engine extension: one new recipe file) | other recipes |
| Shared vocabulary (fit control, shape and region ids) | `schemas/look-<ver>.json` | an additive minor version | existing ids |

Rules that keep additions from breaking anything:

1. **One item, one file, its own version.** Ids are never reused or renamed. Changing an item's meaning is a new version file; released versions are never deleted (they are a few hundred bytes). An item can be **retired**: hidden from lists, still resolving for the projects that use it. The promise to a saved project is: **catalogue values exactly as saved, the breed within `REVISION_DRIFT_TOL_M` of how it was saved (§08), current engine.**
2. **Indexes are generated.** `catalogue/index.json` and the breed list are built from the folders at build time, never hand-edited, so two additions never conflict.
3. **Code never names content.** No breed, pose, colour or preset id appears in `src/` outside tests; every list on screen comes from the catalogue or `breeds.json`. Guard: a scan fails on a catalogue id literal in `src/`.
4. **Items declare what they need** (bones or chains, regions, capabilities). A breed that lacks something an item needs hides that item, with no error; nothing breaks because a breed is older than an item.
5. **Saved projects store values, not just references.** Colours are stored as hex, the pose document is embedded, and every catalogue reference carries its version, so editing the catalogue never changes a saved dog.
6. **Failures stay local.** The loader validates each package and item on its own; one bad file is hidden with a diagnostic and the rest of the app works.
7. **Every item is tested against every breed** in CI (pose evaluation and colour composition are cheap), so a new item or breed can fail only its own row (T14).
8. **Data additions vs engine extensions.** A data addition (breed, variant, pose, colour, markings, collar size or colour) never edits `src/engine/`. An engine extension (a new pattern version, a new collar shape, a new coat generator version) adds exactly one new file beside the old ones and brings its own goldens; it never edits an existing generator. Changing shared engine code changes goldens, which makes it deliberate (§09).

**Geometry-evaluation order** (stated once; every other section points here): fit morph weights → corrective morph weights → skinning with fitted inverse binds → shoulder-height scale → node and world transforms → coat and collar attachment → export-only scaling. Fit changes recompute fitted rest joints and inverse binds once, when the fit is committed, never per frame.

**The evaluator is the reference (R17, D-EVAL-1).** `evaluateGeometry` in `src/engine/` is plain TypeScript over typed arrays, imports neither Babylon nor React, and runs unchanged in the worker and in Node. Babylon may GPU-skin the preview. Parity is checked on the **same mesh**: Babylon's preview against `evaluateGeometry` run on the preview mesh; separately, the build checks that the preview mesh stays within a landmark tolerance of the detail mesh in every golden pose. Trap: comparing vertices across two different meshes is meaningless; a second evaluator that "matches closely" is two sources of truth.

**One geometry source for user placements.** The screen shows the preview mesh; everything the user places (collar position, region taps) is stored against the detail mesh — a landmark-relative parameter or a detail triangle id plus barycentric coordinates — and projected onto the preview only for display. Export always evaluates the detail mesh. The preview LOD is built by gltfpack, so its vertices are a subset of the detail mesh's and share its UVs, weights and morphs (D-STACK-6, unverified until Gate A).

### Deployment

- Vite `base` set to the Pages subpath; relative asset paths; breeds lazy-loaded.
- **Two repos.** `.blend` files, sculpts and build scripts live in the asset repo (Git LFS); the site repo holds only built packages. Pages sites are capped at 1 GB (verified, GitHub Docs "GitHub Pages limits"). Unverified, checked at the gate that needs them (BUILD-PLAN): a soft 100 GB/month bandwidth limit; Pages serving LFS pointers unless the deploy checks LFS out; a cache lifetime of about 10 minutes.
- **Immutable packages, one live index.** Packages live at `breeds/<id>/<rev12>/` and never change. `breeds.json` (fetched `no-store`) maps each breed to its live and previous revision (§08). Trap: a mutable `detail.glb` path would let a new manifest meet an old cached model.
- **Kept on the device.** Loaded packages are stored in Cache Storage keyed by `assetRevision`, so a second visit or breed switch costs no download and an undo of a breed switch works offline.
- **Size budget.** CI fails the release if `breeds/` exceeds the budget in `limits.ts` (`BREEDS_BUDGET_MB`, starting guess 700, replaced by Gate A2's measured package). Whether packages move to an object store is DECISIONS O-HOST.
- **App and package compatibility.** Each `breeds.json` entry carries the package's `rigVersion`, `lookVersion` and `minAppVersion`; a too-old app refuses the package with "A newer version is available — reload", after autosaving. A failed lazy-chunk load (after a deploy deleted old chunks) shows the same prompt.
- **Assets are public.** Anything served can be downloaded, including detail meshes. The owner accepts this; the site licence states the terms.
- **Support without a backend.** A failed export or load offers a diagnostic bundle download (project file, revisions, app version, device, browser, error log, last 50 stage moves). Nothing is sent anywhere.

## 02 / Asset production (summary)

R06 — Authoring, building, checking, approving, releasing and rolling back breeds: [ASSET-PIPELINE.md](ASSET-PIPELINE.md). The browser relies only on the breed package (§08).

## 03 / Rig & retargeting

R07 — each breed owns its armature; breeds share semantic bone and chain ids.

### Rig and schema versioning

The rig is defined in one file, `schemas/rig-<version>.json`: bone ids, parents, chain ids with root and end bones, control ids with ranges, the anatomical frame (origin, axes, normalisation dimensions, ground plane), joint-limit defaults and channel-mask rules. `rig-0.1.0.json` at Gate A holds only the calibration-fixture bones. The canine rig is **complete from the first breed** (D-RIG-2): every bone any feature needs — spine, limbs, paws, tail chain, ear chains, jaw, tongue chain, eyes and eyelids — and every chain's FK/IK ownership, defined from the Gate A2 Labrador and frozen as `1.0.0` at Gate B entry (DECISIONS O-RIG). Its bone list is not repeated here. Trap: a feature switched on later (face, manual posing) must find its bones already in every released package; adding bones to a released breed changes its topology, weights, goldens and saved poses.

Every schema (rig, look, pose, manifest, project, breeds index) carries a semver string. Until the first deploy that offers Save, versions are `0.x` and may break freely. From that deploy, all schemas are `1.0.0` and D-MIGRATE-1 applies:

- **Additive** (minor): a new optional bone, chain, control, region or morph. Old files load unchanged; breeds without it skip it with a capability notice.
- **Breaking** (major): a rename, removal, re-parent or changed meaning. Ships a migrator for the previous major, with tests; migrators chain, so any old file reaches the current version. A file newer than the app is refused, naming both versions.

Trap: never rename a semantic id in a minor version; to a saved file a rename is a removal plus an addition.

### Coordinate and rotation contract

Right-handed glTF coordinates, metres (1 world unit = 1 m). Set `scene.useRightHandedSystem = true` before loading, so the loader's `__root__` carries no handedness flip (unverified; Gate A checks it). Trap: loading before setting handedness gives `__root__` a negative scale and a 180° turn that break parity. Quaternions are stored [x, y, z, w]. Apply rest-relative rotation deltas, never source absolute transforms; keep target rest translations and scales.

### Pose solver

- Compose semantic controls and FK deltas, then resolve pelvis height and paw contacts from the fitted rest's measurements. Paw contact accounts for paw geometry, not bone origins. Built so far: the lowest vertex goes on the floor, after a tail the pose drove below the rest of the dog is swung up about its root to lie on it (`pose/layTailOnFloor.ts`; a preset's tail turn suits a level tail, and a tail that hangs at rest ended under the dog).
- Analytic two-bone IK for two-bone limb chains; constrained FABRIK or CCD for longer chains (O-RIG). Preserve bend planes, joint limits and limb lengths.
- Tail and ear sliders distribute lift, swing and curl along the chain **relative to the fitted rest shape**, so "curl" on an already-curled tail means more curl from that shape, not from straight.
- Breed-specific corrective morphs or preset overrides fix what generic retargeting cannot. A shared gesture is intent, not identical joint angles.
- Unreachable targets clamp without NaN or stretching. Missing modules are skipped with a capability notice.

## 03A / Physical scale

The browser contract (Blender settings that produce it: ASSET-PIPELINE "Human input contract", D-UNIT-1):

- A GLB encodes metres; the runtime uses metres; nothing converts between authoring and preview.
- The loader checks the package's authored-rest bounds against `restBoundsM` in the manifest and rejects a mismatch with a diagnostic.
- Breeds keep their real relative sizes; the camera frames them. Nothing normalises bounding boxes.

### Print sizing

The live scene stays at life size. At export the user chooses a ratio 1:N (scale = 1/N) or a target height, length or width in mm (scale = target mm ÷ posed body dimension mm, §07). Output mm = metres × scale × 1000, applied once to the export copy. STL is millimetres by convention.

## 04 / Poses

### Pose library and composition

R08 — Catalogue presets (`catalogue/poses/`, one versioned file each) for standing, sitting, lying, play bow, begging, a raised paw, running and stretching; tail, ear and expression presets layered on top. **Pose-solve order:** rest → body preset → tail and ear layers → slider edits → paw contacts → corrective morph weights. It decides joint rotations and morph weights; the geometry-evaluation order (§01) turns them into vertices. Correctives are decided last here but applied first in evaluation, as morphs.

**Channel masks.** Each preset declares the channels it owns (bone ids and control ids). A later layer overrides earlier layers only on channels it owns; a slider edit owns its control. Rotations blend by quaternion interpolation. `layers` lists preset `id@version` references in order. `overrides` maps a bone id to a rest-relative quaternion delta: a preset's own bones. `edits` has the same shape plus an owner (`fk` or `ik`) and carries the turns made by hand in Rotate joints and Drag paws, each applied on top of the layers and sliders (below).

A portable pose stores semantic controls and normalised contact targets as its intent, never one breed's resolved joint angles.

### Illustrative pose schema

```json
{
  "schemaVersion": "1.0.0", "rigVersion": "1.0.0",
  "id": "sit-alert", "layers": ["sit@1", "ears-up@1"],
  "controls": {"headTurn": 0.2, "tailLift": 0.5},
  "contacts": {"front.L": {"frame": "body-anatomical-v1", "targetNorm": [0.42, 0.0, -0.25], "contact": "ground"}},
  "overrides": {"head": {"fkDelta": [0, 0.087, 0, 0.996], "owner": "fk"}}
}
```

`controls` are named semantic sliders; `contacts` are keyed by chain id (`front.L`, `hind.R`). `targetNorm` values are fractions of the anatomical normalisation dimensions in the named frame, not metres; the `Norm` suffix names the unit, as `Mm` and `M` do elsewhere. The schema validates keys against the rig's namespaces. Examples here are illustrative; CI validates the fixtures in `tests/fixtures/`, not this file.

### Posing by hand

As built 2026-12-14 (DECISIONS D-POSE-1). Two modes of the Pose step, each entered by its own key, left by Done, and each with a key to the other: **Rotate joints** (`pose.rotate`) and **Drag paws** (`pose.drag`). While one is on, the skeleton is drawn over the dog as handles (a dot per joint, thin bones, the dog's left and right in two colours, the selected one ringed) and a press on a handle belongs to the tool; a press beside every handle, two fingers, and the wheel still turn and zoom the view (§04A).

- **Rotate joints.** A press selects a joint, a drag swings its bone the way the pointer goes, flat to the screen, about the joint; the Twist slider rolls it about its own length. Each joint has a limit, a cone about its rest direction (`src/engine/pose/rigJoints.ts`): past it the turn slows to a stop over `LIMIT_SOFT_DEG`, and the joint is ringed and named as "as far as it turns". A preset that itself bends a joint past its limit widens the limit to that bend.
- **Drag paws.** A paw, the head and the body each have one large handle. A dragged paw or head is followed by its limb (two-bone solve, the knee and hock bending the way they do at rest; the head by its neck); the body handle moves the whole dog. **Lock** plants a paw: it stays where it stands while the body or any joint above it moves. A place a limb cannot reach is shown (dashed line to the place, a hollow ring on it) and counted in words.
- **Tools, both modes:** Undo and Redo of every pose change of the session; Reset this joint; Back to the pose (drops every hand edit and lock, keeps the preset and sliders); Copy left side to right and right to left; the four views.
- **Order.** rest → presets → slider edits → hand edits → locked paws re-solved. A hand edit is a turn ON TOP of what the presets and sliders give that bone, so a slider still moves a hand-posed dog; no solver overwrites an explicit edit: turning a joint of a locked limb by hand unlocks that paw.
- **Saved** in the pose document: `edits` (bone id → `fkDelta`, owner `fk` or `ik`), `bodyMoveNorm` (the body's move in pelvis rest heights) and `contacts` (locked paws, frame `rest-pelvis-height-v1`). All three are optional: a file without them is a dog not posed by hand. "Save as my pose" puts a copy in the project's `myPoses`.
- **Portability, and what is lost.** A hand pose is stored as per-bone turns relative to rest plus lengths in pelvis heights, so it opens on any breed of the same rig and looks like the same gesture. It is NOT re-solved there: on a breed with other proportions a paw that touched the floor, or a locked paw's place, can be a little off, until a handle is dragged again on that breed (which re-solves the locks).
- **Export.** The same `resolveDogState` poses the exported dog (R17); a folded skin is rebuilt as for a preset (§07) and the lowest point is put on the floor. A hand pose that tips a dog whose preset stood adds the warning `WARN-TIPS` ("this pose tips over without a base") to the result; the Pose step says the same before export.
- **Not built:** ring gizmos, per-axis limits, locking the head, renaming a saved pose, moving a saved pose between projects other than inside the project file.

## 04A / Editor UI contract

R15, R16, R18 — The editor follows the mixo-app-style skill (repo `mixocreative/mixo-app-style`, pinned at commit `4efe2765dd3b2dfdf524adafe4028acda4de9b0f`). This section says how it applies to k9; the skill holds the values.

### Look (D-UI-1: Industrial, minimal)

- Light scheme only. 1.5 px ink edges, 6/10 px corners, keys with the bottom lip and an icon plus a word, signal-red primary (one per view), LED status dots with a word, number-face readouts in the screen's language.
- Minimal: no registration crosshairs, tick dials, segmented ornament or dot-grid hero. Progress uses a plain bar.
- `tokens.css` and `base.css` are copied from the skill at the pinned commit, never edited; `palette.css` and `industrial.css` are k9's own, the latter loaded last and scoped `:root[data-ui-style="industrial"]` as the skill directs. Load order: tokens → palette → base → industrial → `touch.css`.
- Components use roles only. Fonts are bundled with their licences. The wordmark comes from the skill's `wordmark/make_wordmark.py` ("mixo" + "K9").

### Guided flow (R23)

The steps: **Breed → Fit → Coat → Colour → Collar → Pose → Face → Export.** Coat appears only for breeds with a procedural coat. Each opens with its one main choice; finer controls sit under "More". Nothing is locked behind an earlier step. The live dog is editable, not certified; printability is decided at export.

**Print profile visible from the start.** The footer (wide) or sheet header (narrow) shows "Print with: Resin · FDM · Full colour", nothing chosen on first run. The Colour step offers the same choice; Export asks only if it is unset. The choice is a remembered preference and is saved in each project's export settings; an opened project's own setting wins over the preference.

### Layout

Two layouts, chosen by width and pointer:

**The 3D view is the app** (owner, 2026-12-14): only the header takes its own band; the viewport fills everything under it at every size, and every other part floats over it with a maximum size, never a fixed one.

- **Wide** (≥ 900 CSS px and a fine pointer): one header row (wordmark, step list, New/Open/Save/language, the primary key); the viewport under it, edge to edge; the step's choices and controls in one narrow floating panel top-left (scrolls, never taller than the view); view keys top-right; readouts (print profile, life size, print size, status) in one small chip bottom-left.
- **Narrow** (phones, < 900 px or a coarse pointer): header row (wordmark, menu with New/Open/Save/language, the primary key); the viewport fills the rest; a bottom dock over the viewport with the step's choices in one scrolling row and the step list in another; the dock grows into a sheet (drags taller) only while a step has more than one row of choices. The status chip floats top-left of the view. Layout respects safe-area insets.
- **Touch (`touch.css`, `@media (pointer: coarse)`):** keys and swatches at least 44 CSS px. This is k9's one override of the skill's dense sizes.
- Cards (breed, preset, collar) use the skill's choice-key class; "More" is a `details`/`summary` disclosure; swatches are the one `ColourSwatch` component.
- **One primary key per view.** Export holds it outside modes; Done holds it in a mode.

### Viewport colours and input

- Scene marks use roles: selection uses the accent role; a region highlight and a problem region each have a named palette role (`--k9-region`, `--k9-problem`). `src/render/roleColors.ts` reads CSS variables. Babylon's default gizmo colours are literals and must be overridden (unverified; checked when gizmos ship). Coat and dog colours are content, not UI.
- Pointer and touch: one finger or a left drag on empty space orbits; on the dog it performs the active tool (region tap or paint in Colour, rotate or drag in Pose). Two fingers pinch-zoom and pan; the wheel zooms; view keys frame, front, side, top. Nothing needs right-drag or a held key. Trap: Babylon's ArcRotateCamera pans on right-drag by default (unverified); disable it.
- States follow the skill's state rules (a rule that changes a key's fill also sets its text and icon colour).

### Words and languages

- Strings come from `src/ui/locale.ts`, which re-exports the skill's copied `locale-base.ts` (unchanged) and adds k9's strings. Breed and preset names are `{en, zh-Hant, ja}`. Gate B ships English with this structure; all three languages before launch.
- Engine words never reach the screen: "Rotate joints" not FK, "model version" not `assetRevision`, "Filament (FDM)" not FDM alone. START-HERE's glossary maps screen words to code words.
- Errors say what happened, what was kept and what to do next, naming only controls on that screen, with a stable diagnostic code.
- Export results: status dot plus a word, "Printable" or "Failed", with any warnings and their fixes listed under it; the word carries the meaning. Beside Printable, one line: "A valid solid. How it prints depends on your printer."

### Guards (CI)

- `tokens.css` and `locale-base.ts` hash-match `vendor/skill-pins.json`; no network fetch.
- No colour literal or inline style in `src/ui/` and `src/stages/`, except `ColourSwatch`, which may set `--swatch` inline because a dog colour is content; it draws the strong hairline border and the accent ring when chosen. `src/render/` takes colours only from `roleColors.ts`.
- The palette fills every role.
- The stage walk (§11), at wide and narrow sizes, presses every key with a real pointer and checks text 4.5:1 and icons 3:1 against the computed fill, and that touch targets are at least 44 px under a coarse pointer.
- Exactly one visible primary per stage and mode.

## 04B / Making it your dog: breed, fit, colour, collar

R20–R23. Each step is one obvious choice with a good default; finer control is under More. A user who taps only breed → Export gets a dog that looks like the breed. Fit control, shape and region ids are the shared vocabulary in `schemas/look-<ver>.json` (versioned like the rig, §03; each package and project records its `lookVersion`). Colours, markings presets, patterns and collar types are catalogue items, one file each (§01 Extension points). This section refers to both by id.

### Breeds and fit

- **Launch set:** about 22 base breeds chosen as shape archetypes, so every major silhouette has a base (DECISIONS O-BREEDS). The set grows by releasing packages, never by code changes.
- **Ear and tail parts (D-PARTS-1).** Ears (erect, drop, rose, button, …) and tails (saber, curled, plume, bob, …) are catalogue parts usable on **any** breed, not shapes locked to one: about half of owners have a mixed breed, and a part swap turns one sculpted body into many believable mixes. A part is a closed solid authored once in a neutral pose, attached to the ear or tail chain every breed has (D-RIG-2) at the chain's root, scaled by that chain's fitted length, skinned to that chain's bones, and unioned into the export solid like the collar (§07). Each breed lists its default ear and tail; the breed's own sculpted ear or tail is hidden by a mask region when a part replaces it. **As built (D-PARTS-2):** no package ships that mask yet, so the own ear or tail is the skin its chain's bones hold more than half of; the hole is capped; the part's root sits on that hole, not on the chain's root joint (a fitted breed's joints do not follow its skin; `findRootAnchor`); the part turns about its own joints with its breed bones' turns; chain length is measured joint to joint; the union is the rebuild of §07 "Posed self-intersection", so a dog with a part is always rebuilt; and the print scale is fixed from the body alone (D-SCALE-1). The Fit step lists them as two rows, Ears and Tail, each starting with "Breed's own".
- **Coat silhouette is part of the sculpt** for long and curly breeds (D-COATSHAPE-2).
- **Mixed breed:** the breed list filters by size class, ear type and coat length, read from each manifest's `traits`; the user picks the closest and goes to Fit.
- **Fit controls:** Build (slim ↔ stocky, chest and muscle), Body length (normal ↔ long), Leg length, Muzzle length (flat ↔ long); Ear part and Tail part (any catalogue part, breed default first); Shoulder height under More.
- **How fit works (`applyFit`).** A proportion value v ∈ [−1, 1] sets two morph weights, `max(0, −v)` on the control's "min" morph and `max(0, v)` on its "max" morph. The fitted rest joint positions are the authored positions plus the same weights times each morph's authored joint offsets (linear). Inverse bind matrices are recomputed from the fitted joints, once per committed change. Contact lengths, landmarks and attachment frames are recomputed from the fitted rest. Ear and tail shapes are the same mechanism with weight 0 or 1. Trap: moving rest joints without recomputing inverse binds deforms the mesh twice; with them, the joints move and no vertex does. **As built (D-FIT-JOINTS, `fitJoints.ts`):** no package authors joint offsets, so each morph's offset for a joint is measured from the mesh: the mean move of the skin at that joint (the vertices its bone shares with its parent's). Rest offsets and inverse binds are recomputed in every resolved state (`resolveDogState`), for the preview, the posing handles and the export alike; the viewport's GPU skin keeps the GLB's inverse binds and is given bone places that draw the same result (`placeViewportBones`). Contact lengths, landmarks and attachment frames are not recomputed yet. Trap: without fitted joints a deep bend turns fitted skin about a joint it has left and turns it inside out; the rebuild of §07 reads that as a hole and breaks the paw off.
- **Shoulder height** is a uniform scale of the fitted dog, shown in cm. Its default is the breed's authored shoulder height; its range is in the manifest. On a breed switch a value the user set is kept and clamped to the new breed's range, with a notice; an unset value takes the new breed's default. It changes life size and 1:N exports only; target-size exports are unaffected.
- **Breed switch:** proportion values and region colours carry over; ear and tail parts carry over (they fit every breed). Fixed topology guarantees regions and collar stay attached; ranges are authored so every fit corner passes (§09).
- **Reference photo:** session-only, beside the viewport; never saved in the project, autosave or diagnostic bundle.

### Colour

R21, D-COLOUR-1 (owner, 2026-12-14): **the owner paints the dog to match their own.** A coat and a pattern are optional starting points; the brush is the feature, because every dog's markings are its own. What is on screen is what a full-colour file holds. How it is held and written: D-COLOUR-2.

Layers compose in a fixed order, each optional except the first: **base colour → lighter belly → pattern → paint → fixed features** (eyes, nose, pads).

1. **Coat** (`colour` stage): one tap on a catalogue colour (yellow, cream, fox red, black, chocolate, white, blue, fawn, sable, brindle, blue and red merle, tricolour, black and tan, parti), or "As the breed". A coat of several colours brings its pattern and that pattern's colours. Lightness slider; **Lighter belly** toggle.
2. **Pattern:** one from the catalogue (tan points, saddle, dark mask, white blaze, white chest, white socks, Irish white, piebald, ticking, brindle, merle, sable, tan points and white), or none. Each of its colour slots has a colour well; Shuffle reseeds its noise.
3. **Paint by hand** (`colour.paint` mode): brush, eraser (back to the coat underneath) and eyedropper (the colour the dog wears at that point); brush colour by the browser's colour well, with the last six used; size 2 mm to 8 cm on the dog itself; soft edge; **Paint both sides** on by default (the dab is repeated at the mirrored rest point); Undo, Redo (40 strokes) and Clear; view keys Front, Side, Back, Top. A notice while the detail mesh is still loading, and one if the paint was moved to a new model.
4. Not built: region colours ("tap an area"), eye and nose colours.

**Pointer in the Paint mode.** A press that lands ON THE DOG paints (mouse: left drag; touch: one finger). A press beside the dog turns the view. Two fingers always turn and pinch-zoom the view, and a second finger landing takes back the dab the first one made. The **Paint / Look** keys give one finger wholly to the view, for a phone where the dog fills the screen. The wheel and the pinch zoom AT the place on the dog under them, to 5 cm from the surface (`CLOSE_UP_M`), because a toe or an eyebrow dot cannot be painted from the distance the orbit about the dog's middle allows; zooming out brings the orbit back to the whole dog, and so does Done. On a phone the tools are the sheet at the bottom (at most 38 % of the height, scrolling inside), and the dog is framed in the part above it.

**Composition rule** (`composeCoat`, pure, `src/engine/colour/`):

- Every colour is stored as sRGB hex (paint as sRGB bytes). Composition runs in linear-light RGB **per vertex of the detail mesh**, and the file is written back in sRGB (3MF) or linear (GLB `COLOR_0`).
- Each layer is a colour and a coverage in 0…1 per vertex; `out = out × (1 − coverage) + colour × coverage`.
- Base, lightness and belly: `mixCoatColour.ts` (the belly and the fixed features are read from the authored vertex colours; `LIGHTNESS_RANGE` and `BELLY_LIFT` in `limits.ts`).
- A pattern is a catalogue item (`catalogue/patterns/<id>/<version>.json`, D-MOD-1) for the versioned `stencil` generator (`stencil.ts`, version 1): colour slots, and layers that each lay one slot through a mask built from the shared rig's bones (skin-weight share), a region the breed's author painted on the detail mesh (`_REGION_MARK_*` vertex attributes, read as `MeshData.regions`; the only mask that follows a breed's own face, so the blaze uses it since version 2: laid by the body's box it missed the short faces of the Pug and the Pomeranian), shares of the body's box, soft balls round a bone, and seeded value noise (integer hash, so the same seed gives the same pattern on every machine), combined by all / any / not and bent by a noise warp for a fur-like edge. All of it is evaluated on the REST mesh, so a pattern follows any fit and pose and fits any breed with those bones. A new pattern is a new file; a change to what the generator draws is a new generator version, and the old one stays (a new KIND of mask is not such a change: every older stencil draws as it did). The project holds a COPY of the stencil with the item's `id@version`, the slot colours and the seed, so a later catalogue edit never changes a saved dog.
- Paint lies over the pattern by its own coverage. Fixed features come last (a multiply by their authored darkness), so a nose stays a nose under white paint.

**One material vs full colour.** With resin or FDM, the Colour step shows one line: "This print uses one material. Dog colours stay as a painting guide." (Not built: a Print preview that shows the one material colour.)

**Paint** (D-COLOUR-2). The paint is a layer over the detail mesh: for each painted vertex a colour and a coverage. While painting it is a dense array; in the project it is sparse (`k9-paint-1`: vertex index, colour, coverage and rest point of each painted vertex, base64, about 15 characters a vertex) with the mesh's `topologyRevision` and vertex count.

- *A stroke.* The pointer's ray meets the engine's own posed positions (`castRay`); the hit goes to the rest mesh by the triangle's barycentric weights; the dab collects the vertices within the brush radius by walking the mesh's edges from the hit (`collectDab`), so it cannot jump through the air from one leg to the other or from the ear to the cheek; coverage falls off from the centre by the soft edge. Within one stroke a vertex takes the most any dab gave it (going over a place twice does not build up); a new stroke does. A fast drag is filled with dabs half a radius apart.
- *Detail.* The smallest mark is one vertex with its edges. Life size on the Labrador draft (51 685 vertices): 3 mm on the head and paws, 6 mm on the trunk (median edge; one in ten trunk edges is over 13 mm). The minimum brush (2 mm) is under one edge on purpose: it paints exactly one vertex.
- *When the model changes* (D-REOPEN-2, a breed switch): the same `topologyRevision` and count keep the paint vertex for vertex. Otherwise each new vertex takes the paint of the nearest old painted point within `PAINT_TRANSFER_REACH_M` (12 mm), the Paint mode says the paint was moved, and the moved layer replaces the old one in the project. Paint is never discarded silently.
- *Parts.* A swapped ear or tail has no paint of its own yet: each of its vertices shows, and exports, the colour of the body nearest it. Planned: a paint layer per part `id@version` and side.

### Photos of the owner's dog

The owner's goal is their own dog, as near as it can be made. Their photos are the reference (D-COLOUR-3). Built in the Fit step (compare shape) and the Paint by hand mode (compare and take colour): `src/stages/photos/`, `src/render/PhotoOverlay.tsx`, `src/engine/colour/photoProjection.ts`.

**Privacy (a rule, not a default).** A photo never leaves the device. The file is read in the browser, scaled down on a canvas (longest side `PHOTO_MAX_SIDE_PX` 1024, JPEG), and kept only in the project: the project file the owner saves and the autosave in `localStorage`. No request carries it; the app has no server to send it to. The panel says so on screen (`photos.privacy`), and the walk (`tests/walk/photo.spec.ts`) fails if the page makes any request other than a same-site GET once a photo exists. Consequence the owner should know: a saved project file CONTAINS the photos, so sharing the file shares them. On open, a photo is kept only if it is a `data:image/jpeg;base64,` URL under `PHOTO_MAX_CHARS`; anything else in its place is dropped (a project file is untrusted).

- *What is kept:* at most one photo per view (side, front, back, top): the picture, its width / height, its opacity, its place, its white balance. `photos` in the project file, additive: a file without it has none.
- *Where it sits:* on the dog, not on the screen. Its place is in metres on the plane across that view through the dog's middle (`PhotoPlace`: across, up, height), so it lines up the same on a phone and a monitor and follows a zoom. The panel's sliders move and size it; a new photo starts 1.4 dog heights tall, centred.
- *The view is held:* while a photo is shown the camera goes to that photo's view and may zoom but not turn; a photo only means something from its own side. Hiding it, another view key, or leaving the step frees the camera.
- *Pick a colour:* a press on the photo gives the brush the mean of a 5 × 5 pixel square there. *White balance:* a press on a spot the owner says is white or grey sets a gain per channel that makes that spot neutral at the same brightness; it corrects the colours TAKEN from the photo (pick, project), not the picture shown.
- *Project colours:* paints from the photo every vertex that is inside the photo on screen, faces the camera (none under about 78° off, full from 53°), and is the nearest surface there (a 512-cell depth grid of the posed dog: the far legs take nothing). Each takes the mean of 3 × 3 photo pixels at its place, faded over the photo's outer 4 %. It is paint like any stroke: one Undo step, saved in `colour.paint`, exported the same way. It paints whatever the photo shows there, the background too where the photo and the model do not line up; aligning is the owner's part, and the brush and eraser tidy the rest.
- *Not built:* dragging the photo with the pointer (sliders only); rotating a photo; marking points on photo and model to align them; removing the photo's background; matching the model's pose to the photo.

### Collars and name tags

- **Types at launch:** none, flat, rolled; each a catalogue item naming its recipe, width, thickness and profile.
- **Fit:** a position slider 0…1 runs along the neck between the manifest's `neckHead` and `neckShoulder` landmarks. The collar is lofted from the fitted detail neck's cross-section at that position, weighted from the nearest neck skin vertices so it bends with the neck, and at print size sunk into the neck by `collarEmbedMm` (`limits.ts`) so it fuses.
- **Tag** (bone, round or heart; optional text): fused to the collar and resting on the chest. Text uses a bundled outline font: Latin and digits always loaded; kana and CJK as a subset font loaded only when the text needs them.
- **Colour:** collar and tag colours from the same swatch picker.
- **Print:** collar and tag are unioned into the export solid, so the result is still one watertight manifold solid. Thickness and text height below the profile's minimum are **warnings** with one-tap fixes (bigger text, remove text, thicker collar, larger print); text is never dropped silently.
- A new collar shape is one recipe file plus one catalogue file; a new size or colour of an existing shape is one catalogue file (§01 Extension points).

## 05 / Face & textures

### Mouth and tongue

R09 — Jaw hinge, teeth on the upper and lower jaw, closed mouth interior, gums and a 3–5 segment tongue chain. Mouth parts are closed solids weighted to the jaw and tongue. For print the tongue root overlaps the mouth floor so it exports connected; a tongue-out pose checks tongue thickness at print size and warns with fixes (thicker tongue, less extension, larger print). Jaw, tongue and eye bones are in every package from the start (D-RIG-2); the Face step uses them. Joint limits keep jaw, teeth and tongue from intersecting in every face preset. Brachycephalic breeds need their own correctives.

### Texture pipeline

R10 — Each package ships:

- UVs for print-resolution colour (no overlapping islands, seams underneath where possible);
- soft 8-bit region masks for the `look-<ver>.json` regions it supports;
- a fixed-features texture (eyes, nose, pads, claws, mouth);
- a **rest-position map**: the authored-rest position of the surface at each texel, stored as 16-bit float so patterns stay sharp;
- its standard coat colours.

The browser composes colour (§04B) at preview resolution live and at print resolution on export. Colour is attached to the surface, so it follows any pose. STL carries no colour; colour leaves only through the full-colour profile (§07).

## 06 / Coat geometry

R03, R11 — Coat is a replaceable module; output is real geometry, never shader-only fur.

- Long and curly breeds have their silhouette sculpted in (D-COATSHAPE-2); every breed prints smooth without a procedural coat.
- Procedural coats (short relief, medium clumps, long locks, curls, cords) per O-COAT, each category with its own gate and pass table (BUILD-PLAN). A breed with a procedural coat ships as a new package id, so existing breeds and saved projects never change. The module interface: it consumes `EvaluatedGeometry` and coat parameters with a seed, and returns closed solids at final print size, attached by stored root positions on the exported detail mesh. Trap: the glTF exporter splits vertices at UV seams and hard normals (unverified), so triangle ids in the `.blend` are not triangle ids in the GLB; attachments are generated against the exported GLB and rejected when `topologyRevision` changes.
- Feature sizes are evaluated in final print millimetres, never in breed units.

## 07 / Export and geometry processing

### Print profiles (R19)

The profile sets detail, checks and format. Minimums live in `limits.ts` and are set by coupons (BUILD-PLAN); starting guesses are in DECISIONS O-FDM.

| Profile | Prints | Detail and checks | Output |
| --- | --- | --- | --- |
| **Resin** | shape, one material | full detail; resin minimums; hollowing per O-OBJECT | binary STL or 3MF |
| **Filament (FDM)** | shape, one material | detail reduced to what a nozzle makes; base per O-FDM; overhang warning | binary STL or 3MF |
| **Full colour** | shape and colour | Mimaki minimums, set by their own coupons | 3MF with colour groups, or GLB with vertex colours (D-COLOUR-2); a textured bundle per O-MIMAKI later |

The profile is part of `ExportSnapshot`; changing it changes only the export copy and Print preview, never the live dog. Profile minimums produce warnings, never the label (D-LABEL-1).

### Manufacturing pipeline

The steps run in this order; the order is what makes scale well defined.

1. Freeze everything that shapes or colours the print into an `ExportSnapshot` (§08A).
2. Evaluate the mesh in the §01 order. If the package ships a mid-resolution mesh plus displacement (DECISIONS O-MESH b), subdivide and displace it here to print detail.
3. **Fix the scale from the posed body** (D-SCALE-1): ratio 1:N gives 1/N; a target height, length or width is measured on the posed body without coat, collar or base. A target on an axis of zero extent is rejected.
4. Generate the procedural coat, if the breed has one, at final print size with the generator version the project stored.
5. Generate collar, tag and base at final print size and the profile's detail.
6. **Resolve posed self-intersection** (below), including coat locks against the body.
7. **Union** every intended solid with Manifold after preflight (finite coordinates, consistent winding, closed and manifold). Invalid input fails with a component-level diagnostic; the Boolean is never trusted on bad input.
8. For full colour, **transfer colour** (below).
9. Write the profile's file, **re-import it**, and check it:
   - **Solid checks (decide the label):** finite coordinates, no degenerate triangles, closed (no boundary edges), every edge shared by exactly two faces, consistent outward winding, no self-intersections, positive volume, and exactly the intended number of separate parts (one, unless the user chose separate parts), so a loose tooth or a floating tag is never Printable.
   - **Profile checks (warnings):** minimum feature thickness and text height, overhangs (FDM).
   - Posed-body bounds against the requested size within `BOUNDS_TOL_MM`; for full colour, each region's centre carries that region's colour.
10. **Label** with one pure function, `decideExportLabel(report)`: **Printable** if every solid check passed, otherwise **Failed** with the failing checks. Warnings are listed beside either label with their fixes. No other code assigns a label (R12, D-LABEL-1).

The summary reports final bounds including collar and base, and the base separately.

### Posed self-intersection

Sitting and lying drive the skin into itself (thigh into belly, elbow into chest). A union of separate solids cannot repair one self-intersecting surface, so (D-SELF-1):

1. **Prevent:** joint limits and breed correctives keep presets from intersecting where anatomy allows.
2. **Detect:** the solid checks of step 9, run on the re-imported posed and scaled body. A surface that is whole (no holes, no flipped faces) but has self-intersecting triangle pairs, or more closed parts than intended, goes to the resolve. A body with neither is never touched: it is exported vertex for vertex.
3. **Resolve** (DECISIONS O-SELF, decided: "remesh when needed"): rebuild the whole posed body as one solid, the union of everything its surface encloses.
   - **Sample.** A regular grid over the body's bounds. A node is inside where the signed count of surface crossings along its column is not zero: a face seen from behind adds one, a face seen from the front takes one away. Trap: never parity. Where the thigh is pushed into the belly the count is 2, and parity would hollow the overlap out. Every node within two voxels of the surface also carries its exact distance to it, so the surface is placed between nodes, not on them.
   - **Extract.** Manifold `levelSet` draws one manifold surface round that field. Sealed air pockets (between thigh and belly, behind a bent knee) are filled; loose crumbs under `RESOLVE_CRUMB_FRACTION` of the body are dropped; sheets that meet at a point are pulled apart by `RESOLVE_NUDGE_VOXELS`.
   - **Voxel.** The finest grid that stays within the device's node budget, `SDF_MAX_VOXELS_DESKTOP` or `SDF_MAX_VOXELS_PHONE` (`limits.ts`). So the voxel is a share of the dog, about 1/270 of its longest side on a desktop: 0.3 mm on an 80 mm sitting dog, twice that at twice the size. The export result reports it ("Rebuilt at 0.32 mm"); detail finer than the voxel is lost. Costs measured on a desktop: `calibration/resolve-report.md`; phones at BUILD-PLAN P5.
   - **Check again.** The rebuilt body is written, re-imported and put through every solid check like any other file. The rebuild is never trusted to be a solid (D-LABEL-1).
   - **Try again.** A rebuild that fails its check is made again, `RESOLVE_ATTEMPTS` times in all, each on a grid `RESOLVE_RETRY_BUDGET` of the last and with the field cleared (`RESOLVE_CLEAR_VOXELS`: no sample is read closer to the surface than that). Why: `levelSet` joins sheets less than a voxel apart at a point wherever a sample falls beside them, hundreds of points on a lying dog, and pulling them apart can push one sheet through the other. Cleared, the sheets come out apart; the surface has twice the triangles, which is why the first try goes uncleared.

In code the detect is step 9's checks, so the order run is write, check, rebuild, write, check (`runExportPipeline.ts`). The rebuild is of the whole body, not a narrow band round the intersecting regions: one grid is simpler than stitching a patch into the untouched skin, and the measured cost allows it.

A rebuilt body has new vertices, so it carries no UVs and no vertex colour. Until colour transfer exists, a rebuilt full-colour export is shape only.

A pose the resolve cannot fix within the ceiling is not a watertight manifold, so it is Failed with fixes (a nearby preset, smaller detail, larger print).

### Colour transfer (full colour)

**As built (D-COLOUR-2): colour per vertex.** With the Full colour profile and a format that can hold colour, the worker composes the coat on the detail mesh with `composeCoat` (the function the viewport shows) and gives every vertex of the mesh that is WRITTEN the colour of the nearest point on the posed body's surface (`transferColours`: nearest vertex by a grid, then the closest point on its triangles, colours mixed by barycentric weight). The written mesh is the welded re-import, or, for a folded pose or swapped parts, the rebuilt solid whose vertices are all new; the one rule covers both. The report says `coloured`.

| Format | How colour is written | Read as colour by |
| --- | --- | --- |
| 3MF | 3MF Materials and Properties extension: one `m:colorgroup` of the distinct sRGB colours, the object's `pid`, and `pid` `p1` `p2` `p3` on every triangle (one index when the three corners agree) | tool chains that implement the extension (lib3mf, 3D Builder; Mimaki 3D Link lists 3MF). Not by filament slicers (PrusaSlicer, Bambu Studio, OrcaSlicer, Cura), which open it as the shape |
| GLB | `COLOR_0` (linear RGB float), metres, one matte material | glTF viewers and services that take vertex-coloured glTF |
| STL | nothing: shape only, whatever the profile | |

Not verified: that a print service's software accepts either file (O-MIMAKI). `tests/walk/paint.spec.ts` reads the colours back out of the 3MF the browser downloaded; `tests/slow/colour-export.slow.ts` checks a painted saddle is on the back in every pose, rebuilt or not: as many square millimetres white in the file as were painted (within 0.75 to 1.15), and no white corner away from the painted skin (the skin, not its vertices: a pose stretches triangles past the reach). Trap: areas, not shares of the skin. A rebuilt folded dog has lost the skin its fold hides, up to a fifth of it, so the same saddle is a larger share of the file.

**Later, for detail finer than the mesh (D-COLOURXFER-2, not built):** Manifold carries per-vertex properties through Booleans. Each vertex carries its UV and a source-component id (body, collar, tag, base). Faces that survive keep the breed UVs and the composed texture. New faces — collar, tag, base, remeshed patches — are unwrapped onto an extra atlas page and take colour from their own source component (collar and tag are flat colours; a remeshed patch samples the nearest body point whose normal agrees within `COLOUR_NORMAL_TOL_DEG`). So chest colour never bleeds onto the collar. Atlas resolution comes from the P4 DPI.

### Failure handling and budgets

- R12 — Failures name the affected components and offer fixes (a nearby preset, smaller detail, larger print, remove tag text). Cancel terminates the worker and returns to export setup with nothing changed. Retry reuses the snapshot unless the user edited first.
- Before each heavy step the worker estimates peak memory from triangle and voxel counts; if it exceeds the device's budget (`limits.ts`, per device class, set by P2 and P5), it stops with "Too detailed for this device" and offers lower detail rather than crashing the tab.
- Preview and export budgets per device class (desktop, Android phone, iPhone) are measured in BUILD-PLAN P2 and P5, never assumed. Starting guesses: preview 30 FPS; export within 60 s on the named phones.

## 08 / Data contracts & repository

### Layout

Asset repo (Git LFS, created at Gate A2):

```text
breeds/<id>/  <id>.blend  sculpt/ (read-only)  landmarks.json
blender/      build.py  validators/  fixtures/
pins.json     Blender version (D-BLENDER-1)
```

Site repo:

```text
tools/k9/     package, check and release commands (TypeScript, Node)
breeds/       <id>/<rev12>/ immutable packages; breeds.json
breeds/_fixture/  tiny synthetic breed so CI runs without the asset repo
catalogue/    poses/ colours/ markings/ patterns/ collars/  (one folder per item, one file per version; index generated)
goldens/      <id>/<pose>.json (§09)
schemas/      rig-<ver>.json look-<ver>.json  *.schema.json
src/          module map in §11
tests/        unit/ fixtures/ saved/ guards/ print/
vendor/       skill-pins.json and the vendored human-code scripts
```

The asset repo owns `k9 build` (Blender export only). The site repo owns everything that hashes, checks or releases: `k9 package` (manifest and hashes from the exported GLB, via glTF-Transform), `k9 check`, `k9 release`, the evaluator, goldens and deployment. The dev server finds local builds through `K9_PACKAGE_ROOT`.

### Breed package

| File | Holds |
| --- | --- |
| `manifest.json` | the fields below |
| `detail.glb` | skinned mesh (per DECISIONS O-MESH) with skeleton, fit and shape morphs, correctives, UVs, region masks |
| `preview.glb` | gltfpack LOD of the same mesh (optional per O-MESH) |
| textures | rest-position map (16-bit float), fixed-features texture, region masks if not in the GLB |

| Manifest field | Type / unit | Notes |
| --- | --- | --- |
| `schemaVersion`, `rigVersion`, `lookVersion` | semver | |
| `id`, `name` | string, `{en, zh-Hant, ja}` | |
| `units` | `"m"` | always |
| `restBoundsM` | [x, y, z] metres | authored-rest bounds; the loader checks them |
| `landmarks` | id → metres | from `landmarks.json`, the independent source the validator also checks against |
| `boneMap`, `capabilities`, `jointLimits` | | |
| `fit` | control id → min/max morph names and joint offsets | |
| `shapes` | default ear and tail part ids, and the mask regions that hide the breed's own ear and tail when a part replaces them | |
| `shoulderHeightM` | default, min, max | |
| `traits` | size class, ear type, coat length | the mixed-breed filter |
| `coatColours`, `lighterBellyDefault` | sRGB hex list, bool | |
| `regions` | region ids shipped | others fall back (§04B) |
| `sourceRevision` | string | provenance only |
| `topologyRevision` | sha256 hex | §08 Revision levels |
| `files` | [{path, sha256}] | every payload file, without exception |
| `licence` | string | |

The manifest never contains `assetRevision` or approval fields.

### Revision levels

None is typed by hand; `k9 package` computes them.

| Revision | What it is | Changes when |
| --- | --- | --- |
| `rigVersion`, `lookVersion` | semver of the schema file | bones, chains, controls, regions or their meaning change |
| `topologyRevision` | sha256 over, for each mesh primitive in glTF order: the vertex count as uint32 little-endian, then the index buffer as uint32 little-endian | the detail mesh's triangles change |
| `assetRevision` | sha256 of the `manifest.json` bytes; its first 12 hex characters name the package folder (`rev12`) | any payload file changes |

Full 64-hex hashes are used everywhere except the folder name. Trap: `assetRevision` is not stored in the manifest, and approval is not stored in the package; either would make the hash depend on itself.

**`breeds.json`** (schema `breeds-index.schema.json`): `{"pug": {"live": "<64 hex>", "previous": "<64 hex>", "rigVersion": "1.0.0", "lookVersion": "1.0.0", "minAppVersion": "1.2.0", "approvedBy": "owner", "approvedOn": "2026-12-13"}}`. The release commit that changes `live` is the approval record. CI re-hashes every payload file against its manifest and every manifest against its folder name.

### Reopening a saved project

`decideProjectLoad(project, breedsIndex, appVersion)` decides every case, one saved-data fixture per case (D-REOPEN-2):

- The project opens on the breed's **live** revision. That is safe because a new revision of the same breed id must be **compatible** (below). If the saved `assetRevision` differs, a notice says so before the first edit; autosave is not written until the user edits, so a look-only open changes nothing.
- A control, shape, region or bone the project uses is missing: list each by name; never drop one silently.
- The breed id is **retired**: open the retired package, which stays deployed and frozen; the notice offers the current breed as a switch.

**Compatible revision rule.** `k9 release` accepts a new revision under an existing breed id only if it keeps the same `topologyRevision`, offers a superset of the controls, shapes and regions, and keeps every golden landmark within `REVISION_DRIFT_TOL_M` of the previous revision. Anything else — retopology, a new UV layout, a removed shape, a silhouette change — ships as a **new breed id** (`pug-2`, D-COATSHAPE-2 generalised); the old id is marked `retired` in `breeds.json`, hidden from the breed list, and keeps one package deployed for its saved projects. Retired packages count against the size budget (O-HOST). A real sculpt improvement therefore reaches old projects only when the user switches to the new id.
- Schema major older: run the migrator chain. Newer than the app: refuse, naming both versions.
- The opened file is never modified; saving writes a new download.

Trap: the promise is **same pose, current engine** — a project stores no geometry, and the site serves one app build. Goldens (§09) keep engine changes deliberate.

### Illustrative manifest fragment

```json
{
  "schemaVersion": "1.0.0", "rigVersion": "1.0.0", "lookVersion": "1.0.0",
  "id": "pug", "name": {"en": "Pug", "zh-Hant": "巴哥犬", "ja": "パグ"},
  "units": "m", "restBoundsM": [0.30, 0.28, 0.12],
  "shoulderHeightM": {"default": 0.28, "min": 0.22, "max": 0.34},
  "traits": {"size": "small", "ears": "folded", "coat": "short"},
  "topologyRevision": "<64 hex>",
  "files": [{"path": "detail.glb", "sha256": "<64 hex>"}, {"path": "restpos.bin", "sha256": "<64 hex>"}],
  "capabilities": ["tail"]
}
```

Values are illustrative, not anatomy.

### Saved project

`project.json` (schema `project.schema.json`, R13):

| Field | Notes |
| --- | --- |
| `schemaVersion`, `projectId`, `appVersion` | |
| `breed` | id, plus the `assetRevision`, `topologyRevision`, `rigVersion` and `lookVersion` it was saved against |
| `fit` | proportion values, ear and tail part `id@version`, shoulder height if set |
| `colour` | `baseHex`, `base` (the coat's `id@version`), `lightness`, `lighterBelly`; `pattern` (the item's `id@version`, a copy of its stencil, slot colours, seed) or null; `paint` (`k9-paint-1`: the painted vertices of the detail mesh, with its `topologyRevision` and vertex count) or null; all colours sRGB. A file without `pattern` or `paint` is a dog without them. Later: eye and nose colours |
| `coat` | type, generator version, parameters and seed, where the breed has a procedural coat |
| `collar` | type id@version, position, colours, tag shape and text |
| `pose` | the §04 pose document, embedded |
| `myPoses` | the project's own poses ("Save as my pose"): a name and a §04 pose document each. A file without it has none |
| `export` | `printProfile`, format (STL or 3MF), ratio or one of `targetHeightMm`/`targetLengthMm`/`targetWidthMm`, base and hollowing options |

Never saved: evaluated geometry, resolved joint angles, the reference photo.

**Autosave** to IndexedDB keyed by project id, last writer wins. After a crash or reload, Restore or Discard; Restore runs `decideProjectLoad`. A failed autosave (quota, private mode) shows a persistent notice recommending Save; it never fails silently.

**Opened files are untrusted input.** A project file is validated against its schema before any field is used, rejected above `PROJECT_MAX_BYTES`, and its strings are shown as text, never as markup. A package is accepted only if every file's hash matches its manifest.

## 08A / Runtime contracts

Typed in `src/contracts/`; each states inputs, outputs, errors and its version rule, and changes only with its consumers in the same commit.

- **`BreedLoadResult`** (AssetRegistry → app): revisions, parsed manifest, CPU mesh data for the evaluator, capabilities, and `ok` or a typed error (`notFound`, `hashMismatch`, `schemaTooNew`, `appTooOld`, `boundsMismatch`) with a diagnostic code. Loads are serialised; a breed switch commits only after its load succeeds, so a failed load keeps the current work. The previous breed's CPU data is kept until the next switch, so undoing a switch needs no network.
- **`EvaluatedGeometry`** (`evaluateGeometry(mesh: MeshData, state: EvaluationState) → EvaluatedGeometry`): per component, `positions: Float32Array`, `indices: Uint32Array`, `uvs: Float32Array`, `sourceComponent` id; frame; units (`M` before scaling, `Mm` after); which transforms are applied.
- **`ExportSnapshot`** (store → worker): an immutable copy of fit, pose and resolved morph weights, coat parameters and seed, colour layers and the active breed's paint, collar and tag, export settings and `appVersion`, plus the verified package buffers transferred to the worker (never re-fetched). Round-trip fixtures exercise every field.
- **Export worker protocol:** every message carries `protocolVersion` and `jobId`. Main → worker: `start(snapshot)`. Worker → main: `progress{jobId, phase, fraction}`, `done{jobId, files, report}` (`files`: path, media type, sha256 each; one STL, or one zip for full colour), `failed{jobId, code, components, fixes}`; `report` carries the label and warnings. Cancel is `worker.terminate()` and a fresh worker (D-CANCEL-1). Messages from an old `jobId` are ignored.
- **Commands** (UI → store, the unit of undo, R14), a closed list: `switchBreed`, `setFit` (proportions, shapes, shoulder height), `setBaseColour` (colour, lightness, lighter belly), `setPattern` (a catalogue pattern copied in, its slot colours, its seed; built), `setPaint` (the spec's `paintStroke`: the whole paint layer after one stroke, erase, Clear, Undo or Redo; built), `setRegionColour`, `setFeatureColour`, `setCollar`, `setCoat`, `applyPreset`, `setControl`, `setPose` (the whole pose after one hand edit: a joint turned, a paw or the body dragged, a lock, mirror, a reset, Undo or Redo; it stands for the spec's `rotateBone`, `moveTarget`, `setOwnership`, `mirror`, `resetChannels`; built), `saveMyPose`, `removeMyPose` (built), `setExportSettings` (profile, format, size, base). One drag is one command, committed on pointer-up; a lost pointer commits what was shown. As built, Undo exists for paint strokes only: `src/state/paintStore.ts` keeps the last 40 paint layers of the session.
- **Stage moves:** `goTo(stageId, reason)` (§11).

## 09 / Verification

One-time gates are in [BUILD-PLAN.md](BUILD-PLAN.md); this section holds the checks that run on every change, and the acceptance tests.

### Regression goldens

- **Per change (fast):** for each breed and each launch preset, the evaluator's bounds, landmark positions and component count against a golden, in Node, on the same evaluator the worker uses. Unfitted-rest and fixture poses compare against Blender-evaluated references (`blender/fixtures/dump_reference.py` output). Fitted states compare against TS snapshots plus invariants (every fitted joint within `FIT_JOINT_TOL_M` of its landmark; recomputing binds moves no vertex), so `applyFit` is never re-implemented in Python.
- **Per release (slow):** the full export matrix (T11), nightly and before `k9 release`.
- Drift beyond tolerance fails CI. Updating a golden is an explicit re-bless commit with a reason.
- `k9 check <breed>` runs one breed; a change to a schema, the solver, the evaluator or the Blender pin runs `k9 check --all`.
- **Saved-data fixtures** in `tests/saved/`: one file per released schema version and one per `decideProjectLoad` case, reopened on every change.
- WebGL checks (stage walk, T07) run in CI if headless software GL works on the runner (settled at Gate 0); otherwise START-HERE lists them as required local checks before every push.

### Acceptance tests

- **T01** / R01, R07: switching breeds keeps physical scale and pose intent; paw contact error is within `CONTACT_TOL_MM` at print size.
- **T02** / R02, R08, R14: presets layer without unintended resets; sliders, Rotate joints and Drag paws, undo and redo, and JSON round-trip reproduce controls, contacts, overrides and their FK/IK owners within tolerance; missing modules give a capability notice.
- **T03** / R06: the pipeline keeps the sculpt, produces normalised weights and closed solids, and computes revisions; the owner reviews deformation and textures; hours per breed are recorded.
- **T04** / R03, R11: every coat category is real geometry, exports Printable and passes its final-scale coupon and print.
- **T05** / R04, R12: exports have the requested bounds, are watertight manifold solids (Printable), import into the named slicer without repair, and the sample print passes inspection.
- **T06** / R05, R16: deploys under a subpath; load, breed switch, export and download work on Chrome desktop, the named Android phone and the named iPhone; memory is released on breed switch.
- **T07** / R17: Babylon's preview matches `evaluateGeometry` on the preview mesh; the preview mesh stays within `LOD_LANDMARK_TOL_M` of the detail mesh in every golden pose.
- **T08** / R13: every saved-data fixture reopens as `decideProjectLoad` predicts; save, reopen and autosave-restore round-trip without loss; malformed and oversized project files are refused with a message.
- **T09** / R15, R18, R23: the counted stage walk passes in all three languages at wide and narrow sizes; the §04A and §11 guards pass and each has a committed failing fixture.
- **T10** / R10, R19, R21: per profile, a fixture dog exports, re-imports and passes; coupons set each minimum and warning fixtures prove each refusal fires; the full-colour print passes P4.
- **T11** / R20, R21, R23: geometry — every launch breed × all eight fit corners (each of build, legs and muzzle at min or max), plus one combined state per breed (sitting, tongue out, collar and tag, maximum build, procedural coat where it has one) × each profile exports Printable at O-SIZE; colour — every breed × every markings preset and a region colour composes without seam breaks (compose only); with defaults only, every breed exports Printable with no warnings on every profile. Before launch, five people who have not seen the app each re-create their dog on a phone, uncoached; every stuck point is fixed or logged.
- **T12** / R22: every collar type and tag fits every launch breed at fit corners, follows every preset without separating, exports Printable, and too-small text is warned with fixes per profile.
- **T13** / R09: every face preset exports Printable on every launch breed; tongue thickness below the minimum is warned.
- **T14** / R24: CI adds a fixture breed, breed variant, pose, colour, markings preset, pattern and collar size, each touching only its own files; every existing golden and saved-data fixture is unchanged; retiring an item hides it from lists while a project that used it still opens with its stored values; a fixture revision that breaks the compatible-revision rule is refused by `k9 release` under the same breed id.

## 10 / Risks & mitigations

| Risk | Kind | Mitigation | Status |
| --- | --- | --- | --- |
| Packages exceed the 1 GB Pages cap or the bandwidth limit | scale | measure the real Labrador at Gate A2; O-MESH; O-HOST; Cache Storage | open |
| A phone runs out of memory during export | failure | memory estimate before each heavy step; per-device budgets from P5; lower-detail retry | open |
| A new breed or item breaks existing ones | change | extension points and rules (§01), item × breed matrix in CI, saved values not references (T14) | mitigated by design |
| Rig lacks a bone a later feature needs | delivery | full rig from the first breed (D-RIG-2), checked at Gate A2 against R02 and R09 | mitigated by design |
| Sit and lie resolve is too heavy | failure | Voxel ceiling per device class (`SDF_MAX_VOXELS_*`); desktop measured (`calibration/resolve-report.md`), phones at P5 | open on phones |
| One person cannot author eight breeds | delivery | O-AUTHOR measured before O-BREEDS freezes; existing rigs (O-RIG) | open |
| A Blender or exporter update re-splits vertices | tooling | Blender pinned (D-BLENDER-1); upgrades are their own reviewed change | mitigated |
| A malicious or huge project file | security | schema validation before use; `PROJECT_MAX_BYTES`; strings never rendered as markup | mitigated by design |
| Detail meshes are copied from the public site | IP | owner accepts; licence states terms | accepted |
| Diagnostic bundle contains the user's project | privacy | only the user downloads it; nothing is sent | mitigated |
| Reference photo | privacy | session-only, never stored | mitigated |
| Open tab meets a newer deploy | failure | `minAppVersion` in `breeds.json`; chunk-load failure prompts reload after autosave | mitigated by design |
| Dependency or licence problem | security | lockfile pins; `npm audit` and a licence list in CI | mitigated by design |
| iPhone WebKit behaves differently | platform | named iPhone checked at every gate; Playwright WebKit in CI as a proxy only | open |
| Mimaki format and colour unknown | tooling | P0c probe at Gate A; P4 | open |
| Library behaviour marked unverified | tooling | each verified at the gate that uses it (O-TOOLS) | open |

## 11 / Code organisation

R18 — The code follows the human-code skill (repo `mixocreative/human-code`; its two CI scripts vendored at a pinned commit in `vendor/`).

### Module map

Each module does one job, named verb-noun, and says so in its first line.

```text
src/engine/     pure, no React, no Babylon:
                composePose  solveContacts  applyFit  evaluateGeometry
                composeColourTexture  patterns/<id>.ts  collars/<recipe>.ts  generateCollar
                resolvePrintScale  resolveSelfIntersection  transferColour
                generateCoat  composePaint  validateGeometry  decideExportLabel  decideProjectLoad
                migrateProject  limits.ts
src/contracts/  the §08A types
src/assets/     loadBreedPackage (AssetRegistry), hash and schema checks
src/state/      projectStore, sessionStore, commands, history, autosave
src/render/     renderScene (Babylon adapter), roleColors
src/worker/     runExportJob and its protocol
src/stages/     registry.ts, goTo, one folder per stage once it has more than one file
src/catalogue/  loadCatalogue: validates each item alone, matches items to breeds by declared needs
src/ui/         shared components, locale.ts, roles only
```

Every `src/engine/` function has plain unit tests before any UI uses it. Guard: an import scan fails if `src/engine/` imports React or Babylon, or `src/stages/` imports Babylon.

### Stages, modes and handles

`src/stages/registry.ts` declares every stage, mode, dialog and job state with its id, kind, title key, owner folder, capability gate and allowed transitions. Ids use screen words (D-IDS-1).

| Id | Kind | Notes |
| --- | --- | --- |
| `boot` | stage | loads `breeds.json` |
| `breed` | stage | breed list with filters |
| `fit` | stage | proportions, shapes, shoulder height, reference photo |
| `colour` | stage | base, belly, markings, region colours, eyes, nose |
| `colour.paint` | mode | "Paint by hand" |
| `collar` | stage | type, position, colours, tag |
| `pose` | stage | presets and sliders |
| `pose.rotate` | mode | "Rotate joints"; a key to its sister mode `pose.drag` |
| `pose.drag` | mode | "Drag paws"; a key to its sister mode `pose.rotate` |
| `face` | stage | expression, mouth, tongue |
| `coat` | stage | only for breeds with a procedural coat |
| `export.setup` | stage | print profile, size, base |
| `export.running` | job state | cancel returns to `export.setup` |
| `export.result` | stage | Printable or Failed, download, fixes |
| `project.open`, `project.recover`, `diagnostics` | dialog | over the current stage |
| `dev.assetPreview` | stage | development builds only |

**Transitions.** The step stages (`breed` … `export.setup`, `face`, and `coat` where present) reach each other in both directions. `export.setup` → `export.running` (Export) → `export.result` (done or failed) or `export.setup` (Cancel). `export.result` → any step stage (Edit) or `export.setup` (Export again). Dialogs open over any stage and close back to it. `boot` → `breed` (first run) or the restored stage (Restore). `goTo` reasons: `user`, `restore`, `exportDone`, `exportFailed`, `cancel`, `capability`.

- Every stage root and control carries `data-ui="<stageId>.<part>"`, unique and never reused.
- Every move goes through `goTo(stageId, reason)` and writes one log line: from, to, reason, project state kept, project state discarded.
- `?where=1` shows stage ids and `data-ui` names on screen.
- The stage walk enters each shipped stage by each way in and leaves by each way out; capability-gated stages are skipped. It counts its checks against `tests/stage-walk.count.json` and fails if the count drops.

### State ownership

| State | Owner | Persists | Resets |
| --- | --- | --- | --- |
| breed and revisions, fit, colour, collar, pose, export settings | projectStore | project file, autosave | New or Open |
| undo history | history | no | New or Open |
| the selected joint, the handles on show, Undo and Redo steps of the pose | poseStore | no | selection on leaving the mode; the steps on New or Open |
| stage, selection, panels, sheet height | sessionStore | no | selection on stage change |
| Print preview toggle, reference photo | sessionStore | never | New or Open |
| print profile preference, language | preferences | localStorage (`mixok9-*-v1`), explicit choices only | never |
| camera | sessionStore | no | never on breed switch |
| loaded packages | AssetRegistry | Cache Storage by `assetRevision` | evicted by the browser |
| GPU resources | renderScene | no | disposed on breed switch |
| export job and snapshot | runExportJob | no | cancel, done or failure |

### Documents and debt

- START-HERE.md (Gate 0): what the app does, stage table, module map, how to run and check, glossary, state map, and recipes (add a stage, a control, a breed, a string), each naming every file the change touches.
- Folder READMEs past about 20 files; a stage folder README names its ways in and out and what each does to the user's work.
- `SIZE-DEBT.md` lists files over about 600 lines with their next cut. This file is one: next cut is moving §10 and §11 into START-HERE once code exists.
- Generated files carry a header naming their source and regenerate command.
- The session handoff lives in the owner's project memory (D-DOCS-1).

## References

- [Blender glTF exporter](https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html)
- [glTF 2.0 specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html): metres, quaternion order, morph-before-skin.
- [Babylon.js coordinate systems](https://doc.babylonjs.com/features/featuresDeepDive/mesh/transforms/coordinateSystems/)
- [Manifold library](https://github.com/elalish/manifold/wiki/Manifold-Library): manifold input, vertex properties, `levelSet`.
- [meshoptimizer / gltfpack](https://meshoptimizer.org/gltf/) and [glTF-Transform](https://gltf-transform.dev/)
- [Vite static deployment](https://vite.dev/guide/static-deploy.html)
- [GitHub Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)

Library behaviour above is documented; compatibility, performance, parity and print quality stay hypotheses until their gates pass.
