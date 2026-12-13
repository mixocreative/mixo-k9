# mixo-k9: Technical architecture and requirements

Version 0.9 | 2026-12-13 | Normative: this file says what the product must do and the contracts code must meet.

| Document | Holds |
| --- | --- |
| TECHNICAL_SPECIFICATION.md (this file) | Requirements, contracts, schemas by reference, UI and code-organisation rules, acceptance tests |
| [BUILD-PLAN.md](BUILD-PLAN.md) | Gates 0–F in order, each with deliverables, fixtures, pass thresholds and the environment table |
| [ASSET-PIPELINE.md](ASSET-PIPELINE.md) | Blender authoring and the asset iteration loop (moves to the asset repo when it exists) |
| [DECISIONS.md](DECISIONS.md) | Decided entries with reasons and rejected options, open decisions with due gate and default, version history |

Numbers that code uses live in `schemas/` and `src/engine/limits.ts` once they exist; prose points there rather than copying them. START-HERE.md (with glossary and state map) is a Gate 0 deliverable.

### Executive summary

Build a browser-based editor that lets any dog owner re-create their own dog — mixed breeds included — and print it. They pick the nearest breed, adjust its fit, colour it, add a collar, pose it and export a physically detailed sculpture for resin, FDM or full-colour (Mimaki) printing. Every step starts from a sensible default, so a first-time user can finish without touching advanced controls; posing bone by bone and painting are there for those who want them. The creator supplies anatomical sculpts; an AI-assisted Blender production pipeline prepares reusable rigged assets. Breed anatomy, pose intent, coat generation and manufacturing geometry remain independent modules. Smooth, posed, physically printed output is the first end-to-end delivery gate; advanced coats follow measured browser export and print tests.

### Product requirements

All requirements live in this table; sections below elaborate them and refer back by ID.

| ID | Requirement | Elaborated in | Tests |
| --- | --- | --- | --- |
| R01 | Switch breeds without losing gesture intent; preserve real-life anatomical dimensions, breed-specific proportions and rest curvature. | §03, §03A | T01 |
| R02 | Combine body, tail, ear and facial presets; allow manual FK and IK editing and portable user-created poses. | §04 | T02 |
| R03 | Support short, medium, long, curly and corded coats as physical printable geometry; colour is a texture on that geometry (R21). | §06 | T04 |
| R04 | Export the posed dog at a user-selected ratio or target dimension in the formats its print profile needs (R19); retain life-size GLB and editable Blender masters. | §03A, §07 | T05 |
| R05 | Run the end-user editor entirely client-side, with static GitHub Pages deployment and no mandatory backend. | §01 | T06 |
| R06 | Minimize manual rigging, UV and fur production while retaining human artistic approval. | §02 | T03 |
| R07 | Each breed owns its mesh, skin weights, inverse bind matrices, rest transforms and segment lengths; breeds share semantic bone identifiers and hierarchy, not identical armatures. | §03 | T01 |
| R08 | Versioned, layered pose presets with channel masks and a documented composition order. | §04 | T02 |
| R09 | Articulated jaw, teeth, mouth interior and tongue that export as intended solids. | §05 | T03 |
| R10 | Portable UVs, region masks and a rest-position map per breed; Print preview of what the chosen profile prints. | §05 | T04 |
| R11 | Coat is a replaceable module; final output contains real relief or solid locks, never shader-only fur. | §06 | T04 |
| R12 | Never label a failed or unverified export as printable; report diagnostics and retry options. | §07 | T05 |
| R13 | Save a project to a user-downloaded file and reopen it; autosave the open project and offer recovery after a crash or reload. | §08 | T10 |
| R14 | Undo and redo every committed edit, including breed switches; one drag is one undo step. | §08A | T02 |
| R15 | The UI ships in English, Traditional Chinese (zh-Hant) and Japanese; diagnostic codes stay machine-readable. | §04A | T11 |
| R16 | Desktop Chrome, Edge, Firefox and Safari, current and previous major version; mobile is a reduced-detail target only. | §01 | T06 |
| R17 | Preview and export evaluate the same geometry; the plain-TypeScript evaluator is the reference. | §01, §08A | T07 |
| R18 | The editor UI follows the mixo-app-style standard and the code follows the human-code standard. | §04A, §11 | T11 |
| R19 | Three print profiles — resin, FDM, full-colour Mimaki — each with its own minimum feature sizes, detail level and output formats; export validates against the chosen profile. | §07 | T05, T12 |
| R20 | Enough breeds to cover most owners, and fit controls (size, build, legs, muzzle, ears, tail) so a mixed-breed dog can start from its nearest breed. | §04B | T13 |
| R21 | Colour any dog in optional layers: base colour (with lighter belly), markings preset, region colours, painted patches; plus eye and nose colour. | §04B, §05 | T12, T13 |
| R22 | Collars in a few types with colour and an optional name tag; they fit the neck automatically and follow the pose. | §04B | T14 |
| R23 | Fool-proof: a guided flow where every step has a good default, finer controls sit under More, defaults are qualified at named profile and size settings, and no choice can produce an export labelled printable that is not. | §04A | T11, T13 |

### Non-goals

- Animation playback, timelines or animated export. Poses are static.
- Mobile authoring at full detail. Mobile is a reduced-detail viewer/editor at most.
- Server-side rendering, accounts, cloud storage or any mandatory backend.
- Guaranteed printability. The app validates geometry; supports, orientation and the print itself remain the user's process.
- Runtime authoring of new breeds. Breeds arrive only as packages from the Blender pipeline.
- Free-form sculpting of the dog's shape. Fit is limited to the authored fit controls, which keeps every result printable.
- Building a dog from a photo. Users match their dog by choosing and adjusting; a photo can sit beside the viewport as a reference image only.
- Importing user-made accessories or meshes. Accessories come from the built-in catalogue.

### Status and evidence

This is a proposed architecture, not an implemented system. No implementation, browser benchmark, slicer round-trip or physical print has yet been completed. Numeric budgets and example schemas are proposals until the stated experiments pass. A feature is accepted only when its asset, pose, export and physical-scale contracts can be verified together.

## 01 / System architecture

Offline authoring → validated breed package → browser asset loader → canonical pose state → retargeting and constraints → skinned preview → export worker → printable mesh validation → download.

### Proposed stack

- Blender Python / bpy: batch asset preparation, landmark fitting, weights, UVs, texture baking and export. Geometry Nodes: reusable coat generators; realize instances before mesh export.

- Vite + React + TypeScript: static application shell, editor panels and typed state. Babylon.js: GLB loading, rendering, skeletons, morphs, picking and gizmos. Keep rendering state outside React render loops.

- TypeScript: pose composition, FK, constrained IK, retargeting and lightweight coat preview. Rust/WASM or existing WASM libraries: heavy mesh processing only when justified by benchmarks.

- Manifold WASM candidate: solid Boolean operations on valid inputs. Evaluate robust volumetric/SDF fallback for difficult fur intersections. Web Workers: export jobs, cancellation and transferable buffers.

- GLB/glTF 2.0: skinned assets and PBR textures. Versioned JSON: manifests, semantic controls, presets and saved projects. STL/3MF: manufacturing outputs.

### Module boundaries

AssetRegistry → RigAdapter → PoseComposer → ConstraintSolver → RenderAdapter. CoatEngine consumes evaluated body geometry and coat metadata. PrintPipeline consumes an immutable evaluated snapshot; it must not mutate the editor. UI communicates through typed commands and selectors; export is asynchronous. Use a single authoritative pose state, not competing Babylon and React state. Define one evaluated-geometry contract for both preview and export: morph weights are applied before skinning, then node/world transforms, coat attachment evaluation and export-only scaling. Compare its output with Blender fixture geometry, not only rendered pixels.

**The evaluator is the reference (R17).** `evaluateGeometry` in `src/engine/` is plain TypeScript over typed arrays. It imports neither Babylon nor React, and runs unchanged in the export worker and in Node (goldens, §09). Babylon may skin on the GPU for the interactive preview; T07 compares that preview with `evaluateGeometry` and both with Blender-evaluated fixtures. Trap: a second evaluator that "matches closely" is two sources of truth; export, goldens and the print path use this one only.

### Deployment

Use relative asset paths and Vite base configuration for GitHub Pages subpaths. Lazy-load breeds and high-resolution detail.

**Two repos.** `.blend` files, source sculpts and build scripts live in a separate asset repo backed by Git LFS. The site repo holds only built packages. Limits that drive this: GitHub Pages published sites are capped at 1 GB (verified, GitHub Docs "GitHub Pages limits"); the rest are unverified, check before Gate A: a soft 100 GB/month bandwidth limit; git rejects files over 100 MB; Pages serves LFS pointer files rather than LFS content unless the deploy Action checks LFS out.

**Immutable packages, one live index.** Built packages are served from `breeds/<id>/<assetRevision>/` and never change after release. A small `breeds.json` maps each breed to its live revision and is fetched with `cache: "no-store"`. Trap: Pages caches files for about 10 minutes with no header control (unverified); a mutable `detail.glb` path would let a new manifest meet an old cached model. Rollback is a revert of `breeds.json` (ASSET-PIPELINE.md).

**Retention is bounded by size, not time.** Each breed keeps its live revision plus the two previous ones on Pages. A CI check fails the release if `breeds/` exceeds the size budget set in BUILD-PLAN Gate 0 (placeholder 700 MB until P0 measures real package sizes); the oldest non-live revisions are dropped first. A saved project whose revision has been dropped reopens on the live revision with a notice (§08).

**Assets are public.** Anything the site serves can be downloaded, including detail GLBs derived from the creator's sculpts. The owner accepts this; the site license states the terms of use.

**Support without a backend.** A failed export or load offers a downloadable diagnostic bundle: the project file, breed and asset revisions, app version, device and browser, and the error log. Nothing is sent anywhere automatically. Do not assume cross-origin isolation or WASM threads are available on static hosting; start with single-threaded workers. Pin dependencies and audit redistribution licenses for code, textures and assets.

## 02 / Asset production (summary)

R06 — How breeds are authored in Blender, built into packages, checked, approved, released and rolled back is in [ASSET-PIPELINE.md](ASSET-PIPELINE.md). The contract the browser relies on is the breed package in §08: a skinned `detail.glb` in metres, an optional `preview.glb`, coat attachments generated against the exported GLB, and a manifest that lists every payload file with its hash.

## 03 / Canonical rig & retargeting

R07 (see the requirements table) — each breed owns its armature; breeds share semantic bone identifiers and hierarchy.

### Rig and schema versioning

The rig is defined in one normative file, `schemas/rig-<version>.json`: bone ids, parents, chain ids with root and end bones, control ids with ranges, the anatomical frame (origin, axes, normalization dimensions, ground plane), joint-limit defaults and FK/IK ownership per chain. Prose never lists bones; it points there. `rig-0.1.0.json` (bones, parents, frame, axes) is a Gate A deliverable because the P0 fixture cannot be exported without it; the full contract (controls, limits, mask precedence, FK/IK switching) is the entry condition of Gate B. The rig stays `0.x` (breaking changes allowed, no migrators owed) until the first public release, which freezes `1.0.0`.

`rigVersion` is the semver of that file; pose, manifest and project schemas carry their own semver strings (`"schemaVersion": "1.0.0"`), never integers. After `1.0.0`:

- **Additive** (minor): a new optional bone, chain, control or morph. Old poses and projects load unchanged; breeds without the new module skip it with a capability notice.
- **Breaking** (major): a rename, removal, re-parent or changed meaning. Requires a registered pose/project migrator (old major → new major, with tests), a rebuild of every breed in the same release, and `k9 check --all`.
- The app loads the current and the previous major version, migrating on load. Older majors are rejected with a message naming the version.

Trap: never rename a semantic ID in a minor version; to saved poses a rename is a removal plus an addition.

### Skeleton contract

Root → pelvis → spine segments → chest → neck → head. Front chains include scapula/shoulder, upper limb, forearm, wrist and paw; hind chains include thigh, lower limb, hock and paw. Tail, ears, jaw, tongue and eyes are optional semantic chains. Actual naming, counts and anatomy require review by a canine rigging specialist.

### Coordinate and rotation contract

Use right-handed glTF coordinates and metres in the runtime (1 world unit = 1 m). Set `scene.useRightHandedSystem = true` before loading; the Babylon glTF loader's `__root__` node then carries no handedness flip, so no root conversion needs applying (P0 verifies this rather than assuming it). Trap: loading before setting handedness gives `__root__` a negative scale and 180° rotation that break evaluated-geometry parity. Store quaternions in [x,y,z,w] order. Preserve target rest translations and scales; apply rest-relative rotation deltas, not source absolute transforms. If axes differ, conjugate deltas through an explicit canonical-to-target basis. Verify multiplication order, nonidentity parent transforms and combined morph-plus-skin evaluation with fixture rigs.

### Pose solver

- Compose canonical FK deltas, then resolve breed-specific root/pelvis height and IK targets using normalized anatomical measurements. Store IK targets in a named coordinate frame with explicit units or normalized anatomical anchors. Ground-contact targets must account for paw geometry, not merely bone origins.

- Use analytic two-bone IK where appropriate; evaluate constrained FABRIK or CCD for multi-joint chains. Preserve bend planes, joint limits, preferred angles and limb lengths. Handle unreachable targets without NaN or stretching.

- Tail and ears preserve natural rest curvature. Distribute semantic lift, swing and curl along normalized chain length; apply per-segment mobility. Missing modules are skipped with a capability notice.

- Use breed-specific corrective morphs or preset overrides when generic retargeting fails. A shared gesture is semantic intent, not a guarantee of identical joint angles or perfect anatomy.

## 03A / Physical scale & interchange

### Mandatory authoring and import contract

Blender: Metric, Unit Scale 1.0, Length unit Millimeters; model each breed at real-life dimensions. Blender units, glTF and the runtime are then all metres, so no unit conversion exists anywhere between authoring and preview. Trap: Unit Scale 0.001 (1 BU = 1 mm) looks natural for print work but, unless the exporter applies scene unit scale (not assumed; v0.4 could not confirm it), writes millimetre-sized numbers as metres, a 1000× error. GLB must encode metres; Babylon.js uses metres internally and displays millimeters where useful. Preserve relative sizes across breeds and use camera framing only. No automatic bounding-box normalization or breed-specific resizing.

### Exporter and loader validation

Use a tested, recorded Blender export profile. The pipeline validator rejects any .blend whose Unit Scale is not 1.0 rather than converting it. If a legacy asset must be converted, convert the complete asset consistently, including mesh, joints, inverse bind matrices, morph offsets and translation animation; never scale only the mesh or apply conversion twice. The loader validates expected physical rest bounds from the manifest and rejects mismatches with actionable diagnostics.

### Print sizing

Keep the live scene at life size. At export, choose ratio 1:N (scale = 1/N) or a target length, width or height in mm (scale = target mm / current posed dimension mm). Uniformly scale the evaluated export copy. For metre coordinates, output mm = metres × scale × 1000. STL uses mm by convention; 3MF explicitly declares millimeter units. Evaluate fur and tongue thickness at final size.

## 04 / Gestures & interactive editor

### Pose library and composition

R08 — Store versioned JSON presets for standing, sitting, lying, running, jumping, begging, stretching and scratching; independent expression, tail and ear presets. Compose in a documented order: rest → body preset → expression/tail layers → user edits → constraints/IK → corrective shapes. This is the **pose-solve order**: it decides joint rotations and morph weights. It is separate from the **geometry-evaluation order** in §01 (morphs → skinning → node/world transforms → coat attachment → export-only scaling), which turns those values into vertices. Corrective shapes are decided last in the pose solve (they depend on the solved joint angles) but are applied as morphs first in geometry evaluation, before skinning. Explicit channel masks prevent unrelated presets from resetting each other. Blend rotations with quaternion interpolation. A portable pose stores semantic controls and normalized anatomical targets as its primary intent; rest-relative FK deltas are available for compatible channels. Define ownership and switching rules when FK and IK affect the same limb, and retain breed-specific exceptions separately.

### Illustrative pose schema

```json
{
  "schemaVersion": "1.0.0", "rigVersion": "0.3.0",
  "id": "sit-pant", "layers": ["sit", "pant"],
  "fkDelta": {"head": [0, 0, 0, 1]},
  "controls": {"jawOpen": 0.4, "tailCurl": 0.2},
  "ik": {
    "front.L": {
      "frame": "body-anatomical-v1",
      "targetNorm": [0.42, 0.0, -0.25],
      "contact": "ground",
      "mode": "locked"
    }
  },
  "overrides": {}
}
```

Keys use two namespaces, both defined by the canonical rig version: `fkDelta` is keyed by **semantic bone ID** (`head`, `tail_01`); `ik` is keyed by **semantic chain ID** (`front.L`, `hind.R`, `head`), each chain naming its root and end bones. `controls` are named semantic sliders. The schema validates each key against the namespace it belongs to. IK `targetNorm` values are in the named normalized frame (the `Norm` suffix is the unit, as `Mm` and `M` are elsewhere) (fractions of the anatomical normalization dimensions), not metres.

The example target is illustrative, not an anatomical measurement. Define the anatomical frame origin, axes (including Y-up), normalization dimensions, ground plane and target semantics in the schema; do not infer them from names. Save semantic controls, target positions and compatible canonical deltas without flattening them into one breed's resolved joint angles. Preserve breed-specific overrides separately. Validate unknown versions, malformed quaternions, missing bones, unsupported controls, conflicting FK/IK ownership and out-of-range values. Test save/load and breed switching with Labrador and Dachshund before expanding the gesture library. CI validates every JSON example in this document against its schema, so an example cannot drift from the contract.

### Editor requirements

- Breed and preset browsers, orbit/pan/zoom, neutral/reset controls, skeleton overlay and selectable bones. FK mode rotates bones in local or world-aligned gizmos; translations limited to appropriate controls.

- IK mode drags paws, head and pelvis targets; show locked contacts and unreachable targets. Define FK/IK switching and prevent solver overwrites of explicit edits.

- Parametric sliders for spine, tail, ears, jaw and tongue; mirror left/right, undo/redo, reset selected channels, save/load pose JSON.

- Switch breed while preserving semantic state and actual size; report unsupported controls. Frame with the camera, never normalize model bounds. Preview print dimensions without resizing the live rig; offer coat detail and Print preview.

## 04A / Editor UI contract

R15, R18 — The editor follows the mixo-app-style skill (`S:\ai\skills\mixo-app-style`, repo `mixocreative/mixo-app-style`). This section says how it applies to k9; the skill holds the values.

### Look and styling source

- **The look is the owner's decision** (DECISIONS.md, due before Gate 0): Flat (the skill's default) or Industrial, and which colour schemes ship (light, dark or both). Every rule below holds for either look.
- `tokens.css` and `base.css` are copied from the skill at a pinned commit, never re-derived or edited; the palette file is k9's own, filling every colour role for every shipped scheme. Load order: tokens → palette → base → Industrial overrides if chosen.
- Components use roles only. No colour literal and no inline style in `src/ui/` or `src/stages/`.
- Fonts are bundled woff2 files with their licences; no runtime web-font requests.
- The wordmark is generated by the skill's `wordmark/make_wordmark.py` ("mixo" + "K9"), never hand-drawn.

### Guided flow (R23)

The left panel is a step list the user can follow top to bottom or jump around in: **Breed → Fit → Colour → Collar → Pose → Export.** Each step opens with its one main choice and a "More" disclosure for the finer controls (lightness, region colours, painting, Size, Rotate joints, Drag paws). The steps are stages in the §11 registry; nothing is locked behind finishing an earlier step. The live dog is editable, not certified printable; printability is decided at export for the chosen profile. Coat (Gate D) and Face (Gate C) appear as steps when their gates ship, giving Breed → Fit → Coat → Colour → Collar → Pose → Face → Export.

**Print method is visible from the start, never forced.** The footer shows "Print with: Resin · FDM · Full colour" with nothing chosen on first run; the user can pick it there at any time, the Colour step offers the same choice inline, and Export asks only if it is still unset. The choice is remembered across projects as a preference and saved in each project's export settings.

### Layout

- **Header** (skill header height): wordmark, project actions (New, Open, Save), language picker.
- **Left panel:** the step list above; inside a step, its choices (breed cards, colour swatches, markings presets, collar types, pose presets).
- **Centre:** the viewport. View keys (frame, front, side, top, orbit, pan) sit top-right as visible keys.
- **Right panel:** controls for the current stage, in the skill's field-row and number styles; every length shows its unit in the number face (mm).
- **Footer:** print method, life-size dimensions (cm), print dimensions at the current export setting (mm), and status.
- **Components:** breed, preset and collar cards use the skill's choice-key class; "More" is a `details`/`summary` disclosure with the skill's left chevron; colour swatches are the one `ColourSwatch` component.
- **Tool modes** (Rotate joints, Drag paws): a hairline frame around the viewport, a mode badge top-left naming the mode, and one mode bar: segmented mode switch → options → contextual actions → Done.
- **One primary key per view.** In a tool mode, Done is the sole primary; outside tool modes, Export may hold it.

### Viewport colours and input

- Scene marks use roles: selected bone and gizmo highlight use the accent role; a locked paw contact and an unreachable target or intersecting region each get a named role entry in the palette file (`--k9-contact`, `--k9-warning-region`), not an ad-hoc colour. `src/render/roleColors.ts` reads CSS variables and re-reads them when the scheme changes. Babylon's default gizmo colours are literals and must be overridden (unverified). Authored coat textures are exempt: they are content, not UI.
- Pointer rules: a drag on the dog performs the active tool; a drag on empty space orbits; pan and zoom have visible keys as well as the wheel. Nothing requires right-drag or a held modifier key. Trap: Babylon's ArcRotateCamera pans on right-drag by default (unverified); disable that and test the arbitration in the stage walk.
- Hover, pressed, focus, disabled and busy states follow the skill's state rules (a rule that changes a key's fill also sets its text and icon colour).

### Words and languages

- UI strings come from the copied `locale.ts`: English, zh-Hant and Japanese. Breed and preset names in manifests and presets are `{en, zh-Hant, ja}` objects. Only an explicit language choice is saved.
- Engine words never reach the screen: "Rotate joints" not FK, "Drag paws" not IK, "model version" not `assetRevision`. GLOSSARY in START-HERE.md maps screen words to code words.
- Errors and refusals say what happened, what was kept, and what to do next, naming only controls on that screen. Each carries a stable diagnostic code for the diagnostic bundle.
- Export results show a status dot plus a word: "Printable", "Slicer-dependent" or "Failed"; the word carries the meaning, not the colour.

### Guards (CI)

- `tokens.css` and `base.css` hash-match the skill at the pinned commit.
- No colour literal or inline style in `src/ui/` and `src/stages/`, with one allowlisted exception: `ColourSwatch` may set `--swatch` inline, because a dog colour is content like a coat texture; every swatch has the strong hairline border and a chosen swatch gets the accent ring; `src/render/` takes colours only from `roleColors.ts`.
- The palette fills every role in every shipped scheme.
- The stage walk (§11) exercises hover and pressed on every key with a real pointer and checks text 4.5:1 and icons 3:1 against the computed fill. Trap: copied tokens make contrast the skill's job only until k9's own palette roles are added; those are checked here.
- Exactly one element with the primary class is visible per stage and mode.

## 04B / Making it your dog: breed, fit, colour, collar

R20–R23. The rule for this whole section: **each step is one obvious choice with a good default, and the finer control is one level down** (under "More"). A user who only taps breed → colour → Export gets a dog that looks like the breed. The ids of every fit control, ear and tail shape, body region, markings preset and collar type are defined once, in `schemas/look-<ver>.json` (versioned like the rig, §03); this section and the code refer to them by id.

### Breeds and fit

- **Launch set: eight breeds chosen as shape archetypes**, so that most dogs, mixed breeds included, have a close starting point: Labrador, Golden Retriever, Dachshund, Pug, Chihuahua, Shiba Inu, Toy Poodle, Pomeranian (DECISIONS O-BREEDS; more only if measured authoring hours allow). Each breed is one package, so the set grows by releasing packages (ASSET-PIPELINE.md), never by code changes.
- **Coat silhouette is part of the sculpt.** A long-coated or curly breed (Golden, Toy Poodle, Pomeranian) ships with its coat's shape and mass sculpted into the detail mesh, so it is releasable before the procedural coat gates (§06); relief and locks arrive later as an upgrade. It still passes every check for the geometry it actually ships.
- **Mixed breed:** the breed list filters by size, ear type and coat length; the user picks the closest and goes to Fit. If nothing is close, the app says so rather than pretending.
- **Fit controls** (on every breed, ids in `look-<ver>.json`):
  - Build (slim ↔ stocky), Leg length, Muzzle length: proportion controls.
  - Ears: the shapes the breed supports (upright, half-up, folded, floppy).
  - Tail: the breed's shapes (curled, straight, sickle, bob).
  - Size, under More: standing shoulder height in cm. A uniform scale of the whole fitted anatomy (joints, anchors, attachments), not a morph. It changes the life-size readout and 1:N exports only; target-size exports are unaffected. The loader's bounds check uses the unfitted rest.
- **How fit works (`applyFit`).** Each proportion control, and each ear and tail shape, sets the dog's **rest anatomy** before any pose: a morph target carries all the shape change, and fitted rest-joint positions with recomputed inverse bind matrices give the skeleton that matches it. IK lengths, anatomical anchors and attachment frames are recomputed from the fitted rest. Pose presets act on top. Trap: moving rest joints without recomputing inverse binds deforms the mesh a second time on top of the morph; with recomputed binds, the joints move and no vertex does. Fixed topology guarantees correspondence (coat roots, regions, paint), not printability: slider ranges are authored so both corners pass, and goldens cover all-minimum, all-maximum and two mixed corners per breed.
- A bob tail is an authored stub shape, never collapsed vertices, and it hides the tail pose controls. Fit values and supported choices survive a breed switch; an unsupported shape falls back to the breed default with a notice.
- **Reference photo:** the user can open a photo of their dog beside the viewport to match by eye. It is session-only: never saved in the project, the autosave or the diagnostic bundle.

### Colour

Layers are composed in a fixed order: **base colour → lighter belly → markings preset → region colours → paint → fixed features** (eyes, nose, pads, claws, mouth). Only the first is needed.

1. **Base colour** — one tap on the breed's standard colours (e.g. Labrador: black, yellow, chocolate). Behind it, a swatch row of real coat colours (black, liver, red, gold, cream, fawn, blue, grey, white), a free picker and a lightness slider. A separate **Lighter belly** toggle (on by default where the breed has it) lightens chest, belly and inner legs.
2. **Markings** — a short visual list of presets (solid, bicolour/tuxedo, tricolour, saddle, mask, points, socks, chest blaze, spotted, merle, brindle), the rest under More. Each preset fills named body regions with one to three colour slots, so it works on every breed and survives a breed switch. Spotted, merle and brindle add a seeded pattern inside their regions; the seed is stored and has a Shuffle key.
3. **Region colours**, under More — "Colour an area": tap a body region on the dog (left and right separately where the region has sides) and give it a colour. This covers a white chest, one dark ear or white socks without any brush skill. Region colours are stored by region id, so they survive a breed switch.
4. **Paint**, under More (`colour.paint` mode, ships at Gate C) — a brush with Paint, Erase, Undo and Done for one-off patches. A stroke is stored as rest-space dabs (point, radius, colour) and only colours the surface it was painted on, never an adjacent limb.

Eye and nose colours are swatch pickers. Every colour is stored as sRGB hex.

**Seams:** patterns, the belly shading and paint are evaluated in rest space through each breed's rest-position map (§05), so they continue across UV seams; UV islands are padded so seams never show a gap.

**Paint and breed switches:** paint belongs to its breed and is stored in the project per breed id and painting-layout revision, independent of undo. Switching breed keeps base, belly, markings and region colours; the old breed's paint is kept inactive and returns when the user switches back. Reopening against a newer painting layout re-rasterises the dabs; if the layout changed incompatibly, the paint is kept inactive with a notice, never applied to the wrong place and never discarded.

**One material vs full colour:** the print method is visible from the start (§04A). When it is resin or FDM, the Colour and Collar steps show one line: "This print uses one material colour. Dog colours stay as a painting guide." Colour is never required. **Print preview** shows the dog as the chosen profile will print it: one material colour for resin and FDM, the full colour texture for Mimaki.

### Collars and name tags

- **Types at launch:** none, flat, rolled. Chain and bandana are later catalogue entries once they pass their own print tests.
- **Fit:** the collar is lofted from the fitted neck's cross-section at the position slider, with skin weights copied from the nearest neck skin vertices so it bends with the neck. At print size it is sunk into the neck by `collarEmbedMm` so it fuses.
- **Tag** (bone, round or heart; optional text): fused to the collar and resting on the chest, never on a free ring. Text uses a bundled outline font covering Latin, digits, kana and CJK, loaded only when a tag has text; CJK has its own minimum height per profile.
- **Colour:** collar and tag colours come from the same swatch picker.
- **Print:** collar and tag are part of the export solid. Connectivity, collar thickness and tag text size are checked after posing, coat and scaling. A failure makes the export "Failed" with one-tap fixes (make text bigger, remove text, thicker collar, larger print); text is never dropped silently.
- New accessory types are catalogue entries in `look-<ver>.json` (geometry recipe, attachment, colour slots), released like breed packages.

## 05 / Facial articulation & textures

### Mouth and tongue

R09 — Jaw hinge bone, teeth attached to upper/lower jaw as appropriate, closed mouth interior, gums and tongue geometry. Use a 3–5 segment tongue chain as a starting template; allow breed-specific counts. Tongue extension may require a morph or controlled translation in addition to curvature. Preserve attachment at the tongue root. Prevent obvious jaw, tooth and tongue intersections; warn when a requested pose is not printable.

Mouth parts follow the same mesh roles as the body (§02): teeth, gums, mouth interior and tongue are closed solids in the detail mesh (or separate closed meshes in the same skinned GLB), weighted to the jaw and tongue chain, with their own morphs. For print, the tongue root must overlap the mouth floor so it exports as one connected solid with the jaw; a tongue-out pose checks the tongue's minimum thickness at final print size (§06 print-aware detail) and warns when the tip falls below the calibrated minimum, suggesting a thicker-tongue morph, less extension or a larger scale. Tongue-out poses enter delivery at Gate C, after closed-mouth smooth prints pass Gate B.

### Other facial controls

Ear and tail shapes are fit choices (§04B); ear bones still take pose. Eye rotation where useful; morph targets for eyelids, lips, cheeks and nose wrinkles. Support panting, neutral and alert expressions as semantic presets. Extreme brachycephalic anatomy needs specific corrective shapes and limits. Morphs and skinning must be evaluated in the same order for preview and export.

### Texture pipeline

R10 — Each breed ships UVs laid out for print-resolution colour (no overlapping islands, seams on the underside where possible), soft region masks for the `look-<ver>.json` regions, a fixed-features texture (eyes, nose, pads, claws, mouth, teeth), a **rest-position map** (the unfitted rest position of the surface at each texel), and its standard coat colours. The browser composes the colour texture from the user's layers in the §04B order, at preview resolution live and at print resolution on export. Patterns, belly shading and paint are evaluated in rest space through the rest-position map, so they cross UV seams unbroken; islands are padded by the calibrated bleed. Colour stays fixed to the surface across poses because it lives on the surface. Use sRGB for colour and linear data for height/normal maps. The "Print preview" toggle shows the dog as the chosen profile will print it. STL carries no colour; colour leaves only through the full-colour profile's formats (§07).

### Manufacturing considerations

A visually valid mouth may contain disconnected teeth, enclosed cavities or fragile tongue tips. Final export must either merge intended connected solids, retain explicitly supported separate parts, or report a failure. Do not silently fill a visible mouth cavity or remove meaningful details. Printability depends on resin, scale, orientation and supports; watertightness alone is insufficient.

## 06 / Coat geometry system

R11 — Treat coat as a replaceable module. Preview geometry may be lightweight; final output must contain real surface relief or solid locks. Do not export shader-only fur as a printable result.

### Coat strategies

- Short: directional height maps or sculpted grooves; subdivide and displace a welded surface with seam-aware sampling. Normal maps are preview only.

- Medium: tapered sculpted clumps attached to the body, with inherited skin weights and overlap at roots.

- Long: guide curves swept into tapered solid locks, using root attachments and additional pose-dependent bending.

- Curly: procedural curl clusters or sculpted relief; avoid thin isolated strands and inaccessible cavities.

- Corded (Komondor/Puli): thick irregular swept cords with stable roots, gravity, body and ground collision, and controlled merging. Use grouped locks for small print scales.

### Attachment and deformation

Store root triangle IDs, barycentric coordinates, tangent frames and deterministic seeds against the exported detail GLB's computed `topologyRevision`. Trap: the glTF exporter splits vertices at UV seams and hard normals and may reorder them (unverified), so triangle IDs in the `.blend` are not triangle IDs in the GLB; attachments generated in Blender against its own mesh will silently land on the wrong triangles. Reject stale attachments when that topology changes; the build regenerates them (ASSET-PIPELINE.md). For simple clumps, transfer normalized skin weights from the body. For long locks, evaluate the skinned root frame then solve guide curves with length constraints, gravity and collision. Generate solid sweeps with caps and consistent winding. Use a deterministic settle pass rather than mandatory real-time simulation. Consider pose-specific coat correctives for extreme sitting or lying poses.

### Print-aware detail

Evaluate feature dimensions in final print millimeters after export scaling, not only relative breed units. Calibrate relief depth, minimum lock diameter and gaps against actual resin prints. Example trial relief range: 0.10–0.50 mm, not a guaranteed printable limit. At small scales simplify clumps, merge adjacent cords and suppress sub-resolution features. Maintain silhouette and attachment; report excessive detail loss.

## 07 / Export and geometry processing

### Print profiles (R19)

The user picks a print profile in `export.setup`; it sets detail level, checks and formats. Profile values live in `src/engine/limits.ts` and are calibrated by BUILD-PLAN prints; the numbers below are starting guesses, not limits.

| Profile | Prints | Detail and checks | Output |
| --- | --- | --- | --- |
| **Resin** | shape, one material | full coat relief; feature and text minimums from resin calibration; hollowing per DECISIONS O-OBJECT | binary STL; 3MF |
| **FDM** | shape, one material | coat relief simplified to what a nozzle can make; base policy per DECISIONS O-FDM; overhang warning for raised paws and open mouths | binary STL; 3MF |
| **Full colour (Mimaki)** | shape and colour texture | feature minimums calibrated for Mimaki on their own, not inherited from resin; colour atlas baked after geometry processing (below) | a textured format the Mimaki preparation software accepts; Mimaki lists OBJ, VRML and 3MF (verified from Mimaki's published 3DUJ-553 specification); which textured bundle, its units and colour fidelity are DECISIONS O-MIMAKI (unverified) |

The minimums live in `src/engine/limits.ts`; starting guesses are in DECISIONS O-FDM and are replaced by calibration prints.

- The profile is part of `ExportSnapshot` and the project's export settings; changing it never changes the live dog, only the export copy and the "Print preview".
- `decideExportLabel` takes the profile, so "printable" always means printable on that profile.

### Manufacturing pipeline

The steps run in this order; the order is what makes the scale well defined.

- Freeze the life-size pose, morphs and coat parameters into an `ExportSnapshot` (§08A). Apply morphs before skinning, then evaluate bind matrices and world transforms.
- **Fix the scale from the posed smooth body.** A ratio 1:N gives scale 1/N directly. A target dimension (`targetHeightMm`, `targetLengthMm` or `targetWidthMm`, one axis) is measured on the posed body without coat and without base, so scale never depends on coat generation and needs no iteration. Reject a target on an axis whose extent is zero. On an export-only copy, uniformly scale; convert metres to millimetres exactly once.
- Coat, collar, tag and base are generated after scale is fixed, at final print size and at the profile's detail level. The export summary and footer report the final bounds including coat and tongue, and the base separately, so the user sees how much the coat added.

- Generate high-resolution coat detail and displacement in the export copy, using final print dimensions for feature thickness; reconcile UV seams and normals. Bake all geometry into a common coordinate system.

- Resolve posed self-intersection (see below) before any merge step.

- Preflight every intended solid for finite coordinates, consistent winding and oriented manifoldness before Boolean processing. Merge intended intersecting closed solids using robust Boolean union — or, if gate P0s shows the named slicer slices overlapping closed shells correctly, export them as overlapping shells and skip the union for that slicer profile. If input is invalid, fail with a component-level diagnostic rather than silently trusting the Boolean. A bounded volumetric/SDF remesh is an explicitly chosen fallback for difficult valid geometry, with stated resolution, memory estimate and detail-loss warning.

- Add the base and stability features chosen in DECISIONS.md (flattened paw contacts, optional plinth, hollowing and drain holes) to the scaled export copy only, never to the live rig. This happens before validation, so validation sees the final object.

- Serialize in the profile's formats (table above): binary STL in millimetres by convention; 3MF with explicit units; the full-colour textured format; optional GLB as a separate baked asset. Then re-import the written file and validate that: finite coordinates, degenerate triangles, edge manifoldness, winding, self-intersections, disconnected components, volume, minimum feature thickness and text size for the profile, and for full colour, that markings land where the source colour placed them (checked by sampling region centres on the re-imported file, P4). Distinguish intentionally separate parts from errors. Compare the posed-body bounds with the requested dimension within the BUILD-PLAN tolerance.

- **Full colour is transferred last.** Remeshing, union, collar, coat and base create surfaces that have no breed UVs, so colour cannot ride along through geometry processing. After the final mesh exists, the worker unwraps it into a new texture atlas and each texel takes its colour from the matching point on the posed pre-merge surfaces, **within the same component** (body texels from the body, collar texels from the collar), so nearby parts never bleed into each other. Seams are padded; texels with no source take the base colour. Atlas resolution comes from the P4-calibrated DPI. Unverified until P4: that a wasm unwrapper fits the worker's memory, and the real usable Mimaki DPI.

- Classify the result with one pure function, `decideExportLabel(report, printProfile, slicerProfile)`: **printable** (every check passed), **slicer-dependent** (passes only because P0s showed the named slicer accepts overlapping or self-intersecting shells; the profile is recorded) or **failed**. No other code assigns a label (R12).

### Posed self-intersection

Sitting, lying and raised-paw poses almost always drive skinned surfaces into each other (thigh into belly, elbow into chest, chin into chest). A Boolean union of separate solids cannot repair a single self-intersecting mesh, so this gets its own strategy, applied in this order:

1. **Prevent** — joint limits and breed-specific corrective morphs keep common poses (all P1 poses) from intersecting where the anatomy allows. Corrective morphs are authored in Blender against the detail mesh.
2. **Detect** — after evaluation and before export, run a self-intersection test on the evaluated detail mesh and report the regions involved.
3. **Resolve** — remesh the posed body into one closed solid with a bounded volumetric/SDF pass (stated voxel size in final print mm, memory estimate, detail-loss warning), restricted to the intersecting regions where the implementation allows. P1 uses this as its baseline for sitting poses.
4. **Accept** — only if gate P0s shows the named slicer slices self-intersecting closed shells correctly, the user may export without resolving; the export is then labelled "slicer-dependent" and records the slicer profile. Never labelled printable without one of these paths passing (R12).

### Failure handling

R12 — Never label a failed union as printable. Provide diagnostics, affected components and retry options (simplified coat, lower detail, adjusted pose or separate parts). Allow cancellation and progress updates. Cancel terminates the worker and returns to export setup; the project and its settings are untouched. Retry reuses the same `ExportSnapshot` unless the user edits first. Use memory estimates before subdivision or volumetric operations. Do not guarantee supports, drainage or successful printing solely from mesh checks.

### Performance budgets to establish

Initial desktop proposals: interactive preview at 30 FPS or better, one active breed, roughly 50k–200k preview triangles and a configurable export cap initially around 1–3 million triangles. These are hypotheses, not validated capacity. Before accepting a triangle cap, measure (gate P2) total browser and worker peak memory, export time, cancellation latency, output size and crash rate on a named integrated-graphics machine and a named high-end desktop. Record results for smooth, medium-clump and dense-lock fixtures at two print scales. Set device-specific pass budgets from those results; reduce detail or scope when a fixture exceeds them. Mobile is a reduced-detail target. Keep worker buffers transferable and release CPU and GPU resources on breed changes.

## 08 / Data contracts & repository

### Suggested layout

Asset repo (Git LFS, §01):

```text
breeds/<id>/  <id>.blend  sculpt/ (read-only)  landmarks.json
blender/      build.py  addon/ templates/ validators/ fixtures/
pins.json     Blender and exporter versions
```

Site repo:

```text
tools/k9/   check and release commands, TypeScript (Node)
breeds/     <id>/<rev12>/ immutable packages; breeds.json live index and approvals
breeds/_fixture/  tiny synthetic breed so CI and agents run without the asset repo
assets/     gestures/ expressions/ coats/
goldens/    <id>/<pose>.json reference results (§09)
src/        module map in §11
wasm/       geometry/ validation/ bindings/
schemas/    rig-<ver>.json look-<ver>.json manifest pose project breeds-index (.schema.json)
tests/      unit/ fixtures/ saved/ integration/ print/
```

Which repo owns what: the asset repo owns `k9 build` (Python inside the pinned Blender) and its validator; the site repo owns `k9 check`, `k9 release`, the evaluator, goldens and deployment. The dev server finds local builds through one setting, `K9_PACKAGE_ROOT`, pointing at the asset repo's `out/`.

### Breed package

manifest.json: schema and rig versions, breed ID, asset URLs, units (always `"m"`), expected life-size rest bounds in metres, semantic bone map, anatomical measurements, optional capabilities, joint limits, preferred bend directions, coat metadata and license; fit controls with their rest-bone offsets, supported ear and tail choices, standard coat colours, the named body-region masks, the region masks, fixed-features texture and rest-position map (§05). Record the source-sculpt revision (provenance only), `rigVersion`, `topologyRevision`, and a `files` list giving every payload file's path and sha256. The manifest never contains `assetRevision` or approval fields. detail.glb: the skinned print-detail mesh with skeleton, morphs and textures. preview.glb (optional): a decimated LOD of the same mesh, same skeleton and weights. Optional height maps, masks, guide data and corrective assets. 

### Revision levels

A package has three revisions, none typed by hand:

| Revision | What it is | Changes when |
| --- | --- | --- |
| `rigVersion` | semver of `schemas/rig-<ver>.json` (§03), set when that file changes | bones, chains, controls or their meaning change |
| `topologyRevision` | sha256 of the exported detail GLB's index buffers and vertex counts, per primitive | the detail mesh's triangles change |
| `assetRevision` | sha256 of the `manifest.json` bytes; the first 12 hex characters name the package folder | any payload file changes, because its hash in the manifest changes |

Trap: `assetRevision` is not stored inside the manifest, and approval is not stored in the package. Either would make the hash depend on itself, and approving would change the bytes it approved. Approval lives in `breeds.json` beside the live pointer: `{"pug": {"live": "41c7…", "approvedBy": "creator", "approvedOn": "2026-12-13", "kept": ["9f3a…", "07be…"]}}`. The release commit that points `breeds.json` at a revision is the approval record. CI re-hashes every payload file against the manifest and the manifest against its folder name.

### Reopening a saved project

A project records the `assetRevision` it was saved against, plus `appVersion` and `coatGeneratorVersion`.

- **Saved revision still deployed:** open it. Show an "Update available" key if the live revision differs; updating is an explicit, undoable action.
- **Saved revision dropped** (retention, §01): open the live revision and say so before the first edit. Autosave is not written until the user edits, so a look-only open changes nothing.
- **A control, morph or bone the project uses is missing** in the revision being opened: list each by name; never drop one silently.
- **`topologyRevision` differs:** regenerate the coat from its stored parameters and seed and say the coat may look different.
- **Rig or schema major differs:** run the registered migrator; with none, refuse and name both versions. A schema newer than the app is refused, never guessed at.
- The downloaded project file is never modified; saving writes a new download.

Trap: "exact" reopening is limited by the app itself. A project stores no geometry and the site serves one app build, so a change to the solver, evaluator or coat generator changes a reopened sculpture just as an asset change would. The promise is **same pose, current engine**; goldens (§09) are what keep engine changes deliberate. All of these rules are one pure function, `decideProjectLoad(project, availableRevisions, appVersions)`, tested with one saved-data fixture per case.

### Illustrative manifest fragment

```json
{
  "schemaVersion": "1.0.0", "id": "pug", "rigVersion": "0.3.0",
  "name": {"en": "Pug", "zh-Hant": "巴哥犬", "ja": "パグ"},
  "units": "m", "restBoundsM": [0.30, 0.28, 0.12],
  "sourceRevision": "pug-sculpt-2",
  "topologyRevision": "9f3a…",
  "coatAttachmentRevision": "9f3a…",
  "files": [
    {"path": "detail.glb", "sha256": "c01d…"},
    {"path": "preview.glb", "sha256": "5e7a…"}
  ],
  "capabilities": ["jaw", "tongue", "tail"],
  "coat": {"type": "short", "heightMap": "fur.png"},
  "tail": {"chain": ["tail_01", "tail_02"],
           "mobility": 0.5}
}
```

Example values are illustrative, not breed anatomy specifications. Validate manifests against JSON Schema and reject incompatible assets with actionable errors. `coatAttachmentRevision` must equal `topologyRevision`; a mismatch means stale attachments and the loader rejects the coat.

### Saved project

project.json (schema `project.schema.json`, R13): schema version, project id, `appVersion`, `coatGeneratorVersion`, breed ID with its `rigVersion`, `topologyRevision` and `assetRevision`, fit values, ear and tail choices, colour layers (base colour and lightness, lighter-belly toggle, markings preset with slot colours and seed, region colours by region id, eye and nose colours, all as sRGB hex), paint dabs stored per breed id and painting-layout revision (including inactive breeds' paint), collar and tag (type, position, colours, tag text), the pose document (§04 schema, embedded), coat type and parameters with seeds, and export settings (`printProfile`, ratio or `targetHeightMm`/`targetLengthMm`/`targetWidthMm`, format, base and hollowing options). The reference photo is never saved. A project never stores evaluated geometry or resolved joint angles; it re-evaluates on load under the rules above.

Projects are user-downloaded files (the durable copy). The app also autosaves the open project to IndexedDB as a convenience browsers may clear:

- Autosave is keyed by project id and guarded by a Web Lock per project, so two tabs never overwrite each other; a second tab opening the same project gets it read-only with a notice.
- After a crash or reload, recovery offers Restore or Discard. Restore runs the same `decideProjectLoad` as opening a file, so recovery against a newer app build follows the same rules.
- A failed autosave (quota, private mode) shows a persistent notice recommending a download; it never fails silently.

## 08A / Runtime contracts

Typed in `src/contracts/`; this section says what each must carry. Every contract states inputs, outputs, errors and its version rule, and changes only with its consumers in the same commit.

- **`BreedLoadResult`** (AssetRegistry → app): the package's three revisions, parsed manifest, GPU-free mesh data for the evaluator, capability list, and either `ok` or a typed error (`notFound`, `hashMismatch`, `schemaTooNew`, `boundsMismatch`, `staleAttachments`) with a diagnostic code. Breed loads are serialized: a newer load request cancels an older one, and a breed switch commits to the store only after its load succeeds, so a failed load keeps the current work.
- **`ExportSnapshot`** (store → worker): an immutable copy of every customisation that shapes or colours the print — fit values and ear/tail choices, pose document and resolved morph weights, coat parameters and seed, colour layers and the active breed's paint, collar and tag, export settings including `printProfile` — plus the breed package referenced by `assetRevision` (verified by hash, not copied) and `appVersion`. Round-trip fixtures exercise every field. Owned by the export job; never shares buffers with the renderer.
- **`EvaluatedGeometry`** (`evaluateGeometry` → coat, print, goldens): indexed typed-array buffers per component, component ids, UVs and colour source per component, coordinate frame, units (`M` before scaling, `Mm` after), and which transforms are already applied.
- **Export worker protocol:** every message carries `protocolVersion` and `jobId`. Main → worker: `start(snapshot, settings)`. Worker → main: `progress{jobId, phase, fraction}`, `done{jobId, files, report}` where `files` is a named bundle (path, media type, sha256 per file) downloaded as one zip so texture paths stay relative, `failed{jobId, code, components, kept}`. Cancel is `worker.terminate()` and a fresh worker, so there is no cancel message to acknowledge. The main thread ignores any message whose `jobId` is not the current job.
- **Commands** (UI → store, the unit of undo, R14): a closed list (`applyPreset`, `setControl`, `rotateBone`, `moveTarget`, `setOwnership`, `switchBreed`, `setFit`, `setCoatColour`, `setMarkings`, `setRegionColour`, `paintStroke`, `setFeatureColour`, `setCollar`, `setCoat`, `setExportSettings`, `resetChannels`, `mirror`). One pointer drag or one paint stroke is one command, committed on pointer-up; a lost pointer or focus change during a drag commits what was shown, never a half state. `switchBreed` is undoable.
- **Stage moves:** `goTo(stageId, reason)` (§11).

### Engineering discipline

Use strict TypeScript, pure solver functions, deterministic fixtures, command-based undo/redo and the contracts above. Keep Blender tooling and web runtime independently testable. CI validates assets, schemas, examples in this document, unit tests and static deployment. Record third-party licenses and provenance.

## 09 / Verification

The one-time gates and their pass thresholds are in [BUILD-PLAN.md](BUILD-PLAN.md). This section holds the checks that run on every change and the acceptance tests.

### Regression goldens

The BUILD-PLAN gates run once; goldens run on every change.

- Each breed has a golden per P1 pose (and per Gate C face pose once it enters): bounds, volume, component count, self-intersection count, minimum feature thickness at a reference print scale, and vertex positions compared within a tolerance against the Blender-evaluated reference.
- Goldens are evaluated headless in Node by the same evaluator the export worker uses, so they test what users export, not a copy.
- CI fails on drift beyond tolerance. Updating a golden is an explicit re-bless commit that names the reason and is reviewed.
- `k9 check <breed>` runs one breed; a change to the rig, any schema, the solver, the evaluator or the pinned Blender runs `k9 check --all`.
- Saved-data fixtures in `tests/saved/`: one file per released pose and project schema version, plus one per `decideProjectLoad` case (revision deployed, dropped, missing control, topology change, migrator, schema too new, autosave restore). Each is reopened on every change.
- Where WebGL is needed (stage walk, T07 preview parity): CI runs them if headless software GL works on the CI runner (unverified, settled in Gate 0); otherwise BUILD-PLAN names them as required local checks before every push, and says so in START-HERE.

### Acceptance tests

- T01 / R01, R07: switch breeds without changing target rest bone lengths or physical scale; the same semantic gesture and normalized targets survive. Define and measure reachable paw contact error in final print millimeters; the former 1% of shoulder height proposal is not an accepted print criterion.

- T02 / R02, R08: layer presets without unintended resets; manual FK/IK edits, undo/redo and JSON round-trip reproduce semantic controls, targets and compatible rotations within fixture-defined tolerances. Missing modules fail gracefully and FK/IK conflicts have deterministic ownership.

- T03 / R06, R09: automated asset pipeline preserves source sculpt, produces valid skin weights, closed intended solids, traceable topology revisions and mouth/tongue articulation; a human reviews extreme poses, deformation artifacts, grooming and texture quality. Record manual repair time per breed.

- T04 / R03, R10, R11: each released coat category has real geometry at export; texture-only preview is distinguishable; no detached intended locks; long coats settle without gross floor/body penetration. Each category passes its own final-scale feature and sample-print test before release.

- T05 / R04, R12: life-size import and print scaling pass calibration; exported sculpture has consistent units, requested final bounds, closed manifold geometry, no detected self-intersections or unintended components; slicer import without repair and a physical sample print pass. Record print process, scale, resin, orientation and supports.

- T06 / R05: static deployment works under a repository subpath; no backend required; asset switching, export cancellation and CPU/GPU memory cleanup verified on the named target devices.

- T07 / geometry parity: preview and export evaluate combined morphs, skinning, parent transforms and coat attachment in the specified order; compare vertex positions and bounds with Blender reference fixtures.

- T08 / performance: measured by gate P2 (merged in v0.5 so the same fixtures and devices are not run twice). Re-run P2 whenever a coat category, export cap or target device changes.

- T09 / optional color 3MF: a named target slicer imports the selected 3MF material/color representation and preserves intended color in its preview or print workflow. Passing core 3MF import alone is insufficient.

- T10 / R13: every saved-data fixture reopens with the outcome `decideProjectLoad` predicts; download, reopen and autosave-restore round-trip a project without loss; two tabs on one project never overwrite each other.

- T12 / R19, R21: for each print profile, one fixture dog exports, re-imports and passes that profile's checks; acceptance coupons per profile pass their minimum feature, gap, connection and text sizes, and separate warning fixtures prove each refusal fires; the full-colour print passes P4.

- T13 / R20, R21, R23: geometry — every launch breed × its fit corners (all-min, all-max, two mixed) × each profile exports and passes; colour — every launch breed × every markings preset and region colour composes without seam breaks (compose only, no export); breed switch keeps colour and parks paint; with only default choices, every launch breed exports printable at the BUILD-PLAN qualified size on every profile. Before release, five owners who have not seen the app each re-create their dog uncoached; every place one gets stuck is fixed or logged.

- T14 / R22: every collar type and tag fits every launch breed at fit extremes, follows the P1 poses without separating from the neck, and its tag text passes or is warned for each profile.

- T11 / R15, R18: the counted stage walk passes in all three languages and every shipped scheme; the §04A and §11 guards pass and each has been seen failing once with its rule broken.

## 11 / Code organisation

R18 — The code follows the human-code skill (`S:\ai\skills\human-code`). This section fixes the k9 specifics so the first commit already complies.

### Module map

Each module does one job, named verb-noun, and says so in its first line.

```text
src/engine/     pure, no React, no Babylon:
                composePose  retargetPose  solveIk  solveContacts
                applyFit  evaluateGeometry  generateCoat  generateCollar
                composeColourTexture  resolvePrintScale
                validateGeometry  decideExportLabel  decideProjectLoad
                migrateProject  limits.ts
src/contracts/  the §08A types
src/assets/     loadBreedPackage (AssetRegistry), manifest and hash checks
src/state/      projectStore, sessionStore, commands, history, autosave
src/render/     renderScene (Babylon adapter), roleColors
src/worker/     runExportJob and its protocol
src/stages/     registry.ts, goTo, and one folder per stage once it has more than one file
src/ui/         shared components, roles only
```

Pure before stateful: every function in `src/engine/` gets plain unit tests before any UI uses it, including the unreachable-target IK case, every `decideProjectLoad` case and every `decideExportLabel` class. Guard: an import scan fails if `src/engine/` imports React or Babylon, or `src/stages/` imports Babylon; it is shown failing once.

### Stages, modes and handles

One registry, `src/stages/registry.ts`, declares every stage, mode, dialog and job state with its stable id, kind, title key, owner folder, capability gate and allowed transitions. Ids use the words the screen uses, so a person can go from screen to code; engine words (FK, IK) stay inside `src/engine/` and the glossary maps them.

| Id | Kind | Notes |
| --- | --- | --- |
| `boot` | stage | loads `breeds.json` |
| `breed` | stage | pick a breed, or Mixed breed → nearest breed |
| `fit` | stage | size, build, legs, muzzle, ears, tail; reference photo |
| `colour` | stage | coat colour, markings, eyes, nose |
| `colour.paint` | mode | "Paint patches" |
| `collar` | stage | type, position, colours, name tag |
| `pose` | stage | presets are actions here, not a mode |
| `pose.rotate` | mode | "Rotate joints" (FK) |
| `pose.drag` | mode | "Drag paws" (IK) |
| `face` | stage | enters at Gate C |
| `coat` | stage | enters at Gate D |
| `export.setup` | stage | print profile, scale, base |
| `export.running` | job state | cancel returns to `export.setup` |
| `export.result` | stage | outcome field: printable, slicerDependent, failed |
| `project.open`, `project.recover`, `diagnostics` | dialog | over the current stage |
| `dev.assetPreview` | stage | development builds only (ASSET-PIPELINE step 4) |

- Every stage root and control carries `data-ui="<stageId>.<part>"`, unique and never reused (`export.setup.targetHeightMm`).
- All moves go through `goTo(stageId, reason)` against the registry's transitions; each move writes one structured log line (from, to, reason, work carried, work dropped). The diagnostic bundle includes the last 50 lines.
- `?where=1` shows stage ids and `data-ui` names on screen.
- A browser stage walk enters every stage by each door and leaves by each exit, counts its checks and fails if the count drops.

### State ownership

START-HERE.md holds the full map; the rules that shape the code:

| State | Owner | Persists | Resets |
| --- | --- | --- | --- |
| breed and revisions, fit, colour layers, collar, pose document, coat settings, export settings | projectStore | project file, autosave | on New or Open |
| undo history | history | no | on New or Open |
| stage, mode, selection, panels | sessionStore | no | selection on stage change |
| Print preview toggle, reference photo | sessionStore | no (never saved anywhere) | on New or Open |
| print method preference | preferences | localStorage | never |
| camera | sessionStore | no | never on hot reload or breed switch |
| loaded breed package, GPU resources | AssetRegistry, renderScene | browser HTTP cache | disposed on breed switch |
| export job and its snapshot | runExportJob | no | on cancel, done or failure |
| language, colour scheme | preferences | localStorage (`mixok9-*-v1`), explicit choices only | never |

### Documents and debt

- START-HERE.md (Gate 0): what the app does, the stage table, module map, how to run and check, glossary, state map, and recipes for adding a stage, control, breed and translated string, each naming every file the change touches.
- Folder READMEs once a folder passes about 20 files; a stage folder README says the doors in, the ways out and what each does to the user's work.
- `SIZE-DEBT.md` lists files over about 600 lines with their next cut; size alone never forces a split.
- Generated files carry a header naming their source and regenerate command.
- CI runs the skill's `commits-check.mjs` (each commit builds alone) and `folder-maps.mjs`.
- The session handoff lives in the owner's project memory, not in the repo, so there is one copy.

### Reference sources

- [Blender glTF exporter documentation](https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html)
- [glTF 2.0 specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html): metres, quaternion order, morph-before-skinning and skin data.
- [Babylon.js coordinate systems](https://doc.babylonjs.com/features/featuresDeepDive/mesh/transforms/coordinateSystems/): glTF loader handedness and root conversion.
- [Manifold library](https://github.com/elalish/manifold/wiki/Manifold-Library): oriented manifold input requirement.
- [3MF specifications](https://3mf.io/spec/) and [compatibility matrix](https://3mf.io/compatibility-matrix/): units, materials extension and reported slicer support.
- [Vite static deployment](https://vite.dev/guide/static-deploy.html)

Primary format and library behavior above is documented; application compatibility, performance, export parity and print quality remain hypotheses until the prototype gates run.
