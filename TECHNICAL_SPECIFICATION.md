# mixo-k9: Technical architecture and requirements

Version 0.6 (revised from v0.5 after a second review) | Client-side canine posing and printable sculpture platform | 2026-12-13

v0.6 changes: new §02A asset iteration workflow (build, validate, hot-reload preview, goldens, approve, release, rollback); three computed revision levels with load rules for saved projects; coat attachments generated against the exported GLB; preview LOD built with transferred morphs; pinned Blender; protection for hand repairs and recorded approval; rig/schema semver rules; two-repo storage, immutable packages and a live index; regression goldens; GLB byte budget in P0; diagnostic bundle and public-asset license.

v0.5 changes: one skinned print-detail mesh replaces the runtime cage-to-detail binding; authoring moves to Blender Unit Scale 1.0 (metres); posed self-intersection gets a named strategy; a slicer overlap test decides whether in-browser Boolean union is needed; requirements are one table; non-goals, base/stability/hollowing decisions and a project schema are added; P2 absorbs T08.

### Executive summary

Build a browser-based editor that lets users select a dog breed, apply reusable gestures, articulate individual bones, customize facial expressions and export a physically detailed 3D-printable sculpture. The creator supplies anatomical sculpts; an AI-assisted Blender production pipeline prepares reusable rigged assets. Breed anatomy, pose intent, coat generation and manufacturing geometry remain independent modules. Smooth, posed, physically printed output is the first end-to-end delivery gate; advanced coats follow measured browser export and print tests.

### Product requirements

All requirements live in this table; sections below elaborate them and refer back by ID.

| ID | Requirement | Elaborated in | Tests |
| --- | --- | --- | --- |
| R01 | Switch breeds without losing gesture intent; preserve real-life anatomical dimensions, breed-specific proportions and rest curvature. | §03, §03A | T01 |
| R02 | Combine body, tail, ear and facial presets; allow manual FK and IK editing and portable user-created poses. | §04 | T02 |
| R03 | Support short, medium, long, curly and corded coats as physical printable geometry, alongside optional color textures. | §06 | T04 |
| R04 | Export posed STL and optionally color-capable 3MF at a user-selected ratio or target dimension; retain life-size GLB and editable Blender masters. | §03A, §07 | T05 |
| R05 | Run the end-user editor entirely client-side, with static GitHub Pages deployment and no mandatory backend. | §01 | T06 |
| R06 | Minimize manual rigging, UV and fur production while retaining human artistic approval. | §02 | T03 |
| R07 | Each breed owns its mesh, skin weights, inverse bind matrices, rest transforms and segment lengths; breeds share semantic bone identifiers and hierarchy, not identical armatures. | §03 | T01 |
| R08 | Versioned, layered pose presets with channel masks and a documented composition order. | §04 | T02 |
| R09 | Articulated jaw, teeth, mouth interior and tongue that export as intended solids. | §05 | T03 |
| R10 | Portable UVs and baked breed textures; monochrome preview of printable detail. | §05 | T04 |
| R11 | Coat is a replaceable module; final output contains real relief or solid locks, never shader-only fur. | §06 | T04 |
| R12 | Never label a failed or unverified export as printable; report diagnostics and retry options. | §07 | T05 |

### Non-goals

- Animation playback, timelines or animated export. Poses are static.
- Mobile authoring at full detail. Mobile is a reduced-detail viewer/editor at most.
- Server-side rendering, accounts, cloud storage or any mandatory backend.
- Guaranteed printability. The app validates geometry; supports, orientation and the print itself remain the user's process.
- Runtime authoring of new breeds. Breeds arrive only as packages from the Blender pipeline.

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

### Deployment

Use relative asset paths and Vite base configuration for GitHub Pages subpaths. Lazy-load breeds and high-resolution detail.

**Two repos.** `.blend` files, source sculpts and build scripts live in a separate asset repo backed by Git LFS. The site repo holds only built packages. Limits that drive this (all unverified, check before Gate A): GitHub Pages sites are capped near 1 GB with a soft 100 GB/month bandwidth limit; git rejects files over 100 MB; Pages serves LFS pointer files rather than LFS content unless the deploy Action checks LFS out.

**Immutable packages, one live index.** Built packages are served from `breeds/<id>/<assetRevision>/` and never change after release. A small `breeds.json` maps each breed to its live revision and is fetched with `cache: "no-store"`. Trap: Pages caches files for about 10 minutes with no header control (unverified); a mutable `detail.glb` path would let a new manifest meet an old cached model. Rollback is a revert of `breeds.json` (§02A).

**Assets are public.** Anything the site serves can be downloaded, including detail GLBs derived from the creator's sculpts. The owner accepts this; the site license states the terms of use.

**Support without a backend.** A failed export or load offers a downloadable diagnostic bundle: the project file, breed and asset revisions, app version, device and browser, and the error log. Nothing is sent anywhere automatically. Do not assume cross-origin isolation or WASM threads are available on static hosting; start with single-threaded workers. Pin dependencies and audit redistribution licenses for code, textures and assets.

## 02 / Blender asset production

### Human input contract

Supply a neutral standing sculpt with clear limb separation, consistent orientation and real-life anatomy. Author at actual size in Blender Metric, Unit Scale 1.0 (1 BU = 1 m), Length unit Millimeters, so the artist reads millimetres while the file stores metres. Mark pelvis, spine, shoulders, elbows, wrists, hips, stifles, hocks, paws, jaw hinge, ear roots and tail root/tip. For open-mouth posing, model or approve mouth interior, teeth, gums and tongue. Specify coat regions, growth direction and reference appearance. Identify each intended print solid and whether it is closed and consistently oriented; record any intentionally separate parts.

### Mesh roles and topology revisions

Two versioned topologies, not four:

- **Source sculpt** — the creator's original. Never modified; never shipped to the browser.
- **Detail mesh** — the high-resolution, closed print surface derived from the sculpt. It is skinned directly to the breed skeleton (weights transferred in Blender from the cage, then cleaned), carries the morph targets, and ships as its own skinned GLB. Coat roots attach to this mesh as exported (see §06). Its `topologyRevision` is computed from the exported GLB (§08), never typed.

The **deformation cage** is an authoring aid only: a clean low-poly mesh used to paint and inspect weights before transfer. No runtime cage-to-detail binding exists, because glTF has no portable way to express one and a browser implementation would be a large unscoped job. Trap: if weight transfer to the detail mesh produces artifacts, fix them in Blender on the detail mesh; do not reintroduce a runtime binding.

The **preview LOD** (optional) is a build output, never hand-edited. Trap: Blender will not apply a Decimate modifier to a mesh that has shape keys (unverified), so the build decimates a basis-only copy of the detail mesh, then transfers weights and each morph target from the detail mesh by closest-surface projection. Coat roots are stored as surface positions on the detail mesh and re-projected onto the preview mesh at build time; the preview coat is labelled approximate, and export always evaluates the detail mesh. P0 verifies the transferred morphs against the detail mesh within a fixture-defined tolerance.

### AI-assisted authoring stages

- Import and normalize transforms without changing physical size; retain original sculpt. Retopologize or create a deformation cage; preserve silhouette and joint loops. Transfer cage weights to the detail mesh and clean them. Automated remeshing is not guaranteed to produce animation-quality topology.

- Fit a canonical deformation rig to landmarks; preserve semantic names, hierarchy and axis conventions. Set rest matrices and breed-specific limits. Generate weights, normalize influences and inspect joint deformation.

- Create UVs, bake color and PBR maps; use licensed references or procedural textures. Separate color, normal and true height maps. Avoid treating image texture as printable detail.

- Generate coat geometry from masks and guide curves; transfer weights or store root attachments. Generate attachment data against the exported detail GLB, not the Blender mesh, and version it against that GLB's computed `topologyRevision`; regenerate it after any detail-mesh change. Create preview and export detail variants. Bake unsupported modifiers or implement their equivalent at runtime. Verify that the chosen GLB export profile preserves both skinning and morph targets.

- Test standing, sitting, lying, raised paw, mouth opening and tail extremes. Export GLB plus manifest, report and editable BLEND. Blender IK is optional for authoring QA; constraints/drivers are not portable GLB runtime logic.

### Automation boundary

An AI coding agent can write and run scripts only with actual Blender execution access. Prefer a deterministic add-on or headless batch CLI over per-breed improvisation. Human approval is mandatory for anatomy, weight artifacts, fur flow and texture quality. Plan explicit artist repair time for topology, weights, mouth interiors and grooming; automation success does not remove that work. Record seeds, inputs, topology revisions and validation results. Never overwrite source sculpts.

**Pinned tools.** The Blender version and glTF exporter version are pinned in the asset repo; the validator rejects a build from any other version. Trap: an exporter update can reorder or re-split vertices, which changes every `topologyRevision`, every coat attachment and every golden fixture at once. Upgrading Blender is its own reviewed change that rebuilds all breeds and re-blesses goldens (§09).

**Hand repairs are protected.** Each pipeline stage (cage, weights, UVs, textures, grooming, correctives) records its output in the build report as `generated` or `hand-edited`. A script refuses to regenerate a hand-edited stage unless run with an explicit overwrite flag, and even then first saves a numbered copy of the `.blend`. `.blend` files cannot be merged, so one writer (a person or a script run) edits a given breed file at a time; the asset repo locks it (Git LFS file locking, unverified) while it is checked out for editing.

**Approval is recorded.** A package ships only with `approvedBy`, an approval date and the `assetRevision` that was approved in its manifest. CI rejects a package whose bytes no longer match the approved `assetRevision`.

## 02A / Asset iteration workflow

The same loop serves a weight fix, a mesh edit, a new morph and a new breed. Target: under one minute from saving a `.blend` to seeing the change in the local browser.

1. **Edit** the breed `.blend` in the asset repo (never the source sculpt). Take the file lock first.
2. **Build:** `k9 build <breed>` runs the pinned Blender headless (`blender -b <file> --python build.py`, unverified invocation) with the recorded export profile. It writes `detail.glb`, the preview LOD, coat attachments, the manifest and a build report into `out/<breed>/<assetRevision>/`, computing `topologyRevision` and `assetRevision` from the exported bytes (§08) and regenerating coat attachments when topology changed.
3. **Validate** (part of build): rejects wrong Unit Scale, wrong Blender version, unnormalized weights, open intended solids, missing semantic bones, morphs or controls, rest bounds outside the manifest, and a GLB over the breed's byte budget (§09 P0).
4. **Preview:** the local dev server watches `out/` and reloads the breed in place, keeping the current pose, camera and coat settings, and showing what changed (revision levels, §08).
5. **Check:** `k9 check <breed>` runs that breed's golden fixtures (§09). A change to the shared rig, a schema, the solver, the evaluator or the pinned Blender runs `k9 check --all`. Drift fails; updating a golden is an explicit, reviewed re-bless.
6. **Approve:** the creator reviews anatomy, weights, fur flow and texture in the browser and records approval against the `assetRevision`.
7. **Release:** copy the package to `breeds/<id>/<assetRevision>/` in the site repo (one commit), then point `breeds.json` at it (a second commit). CI re-runs schema, golden and deployment checks.
8. **Live:** the app fetches `breeds.json` uncached and then immutable package files.
9. **Rollback:** revert the `breeds.json` commit. The previous two revisions of every breed stay deployed so rollback never needs a rebuild. Saved projects reopen under the §08 revision rules.
10. **New breed:** the same steps, plus its own landmarks, goldens for every P1 pose and a P3 pose-portability run before it is listed in `breeds.json`.

## 03 / Canonical rig & retargeting

R07 (see the requirements table) — each breed owns its armature; breeds share semantic bone identifiers and hierarchy.

### Rig and schema versioning

`rigVersion` is the semver of the one canonical canine rig (`1.2.0`); pose, manifest and project schemas carry their own semver.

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

### Calibration gate — before asset production

Create a 100 mm cube, a 100 mm bone chain and a mesh with skinning, morphs, translation animation and a nonidentity parent transform in Blender at Unit Scale 1.0. Include a fixture that exercises morph and skinning at the same time. Verify GLB and runtime dimensions of 0.100 m, evaluated vertex and bound parity, and correct orientation. Export at 1:1 and 1:10; slicer bounds must be 100 mm and 10 mm respectively, within max(0.1%, 0.02 mm) — a pure percentage at 1:10 would demand 0.01 mm, at the limit of slicer display precision. Test two differently sized breeds and verify switching never changes their physical scale. Record the Blender exporter profile and its measured unit behavior; do not infer that behavior from settings alone.

## 04 / Gestures & interactive editor

### Pose library and composition

R08 — Store versioned JSON presets for standing, sitting, lying, running, jumping, begging, stretching and scratching; independent expression, tail and ear presets. Compose in a documented order: rest → body preset → expression/tail layers → user edits → constraints/IK → corrective shapes. This is the **pose-solve order**: it decides joint rotations and morph weights. It is separate from the **geometry-evaluation order** in §01 (morphs → skinning → node/world transforms → coat attachment → export-only scaling), which turns those values into vertices. Corrective shapes are decided last in the pose solve (they depend on the solved joint angles) but are applied as morphs first in geometry evaluation, before skinning. Explicit channel masks prevent unrelated presets from resetting each other. Blend rotations with quaternion interpolation. A portable pose stores semantic controls and normalized anatomical targets as its primary intent; rest-relative FK deltas are available for compatible channels. Define ownership and switching rules when FK and IK affect the same limb, and retain breed-specific exceptions separately.

### Illustrative pose schema

```json
{
  "schemaVersion": 1, "rigVersion": "1.2.0",
  "id": "sit-pant", "layers": ["sit", "pant"],
  "fkDelta": {"head": [0, 0, 0, 1]},
  "controls": {"jawOpen": 0.4, "tailCurl": 0.2},
  "ik": {
    "front.L": {
      "frame": "body-anatomical-v1",
      "target": [0.42, 0.0, -0.25],
      "contact": "ground",
      "mode": "locked"
    }
  },
  "overrides": {}
}
```

Keys use two namespaces, both defined by the canonical rig version: `fkDelta` is keyed by **semantic bone ID** (`head`, `tail_01`); `ik` is keyed by **semantic chain ID** (`front.L`, `hind.R`, `head`), each chain naming its root and end bones. `controls` are named semantic sliders. The schema validates each key against the namespace it belongs to. IK `target` values are in the named normalized frame (fractions of the anatomical normalization dimensions), not metres.

The example target is illustrative, not an anatomical measurement. Define the anatomical frame origin, axes (including Y-up), normalization dimensions, ground plane and target semantics in the schema; do not infer them from names. Save semantic controls, target positions and compatible canonical deltas without flattening them into one breed's resolved joint angles. Preserve breed-specific overrides separately. Validate unknown versions, malformed quaternions, missing bones, unsupported controls, conflicting FK/IK ownership and out-of-range values. Test save/load and breed switching with Labrador and Dachshund before expanding the gesture library.

### Editor requirements

- Breed and preset browsers, orbit/pan/zoom, neutral/reset controls, skeleton overlay and selectable bones. FK mode rotates bones in local or world-aligned gizmos; translations limited to appropriate controls.

- IK mode drags paws, head and pelvis targets; show locked contacts and unreachable targets. Define FK/IK switching and prevent solver overwrites of explicit edits.

- Parametric sliders for spine, tail, ears, jaw and tongue; mirror left/right, undo/redo, reset selected channels, save/load pose JSON.

- Switch breed while preserving semantic state and actual size; report unsupported controls. Frame with the camera, never normalize model bounds. Preview print dimensions without resizing the live rig; offer coat detail, color and monochrome modes.

## 05 / Facial articulation & textures

### Mouth and tongue

R09 — Jaw hinge bone, teeth attached to upper/lower jaw as appropriate, closed mouth interior, gums and tongue geometry. Use a 3–5 segment tongue chain as a starting template; allow breed-specific counts. Tongue extension may require a morph or controlled translation in addition to curvature. Preserve attachment at the tongue root. Prevent obvious jaw, tooth and tongue intersections; warn when a requested pose is not printable.

Mouth parts follow the same mesh roles as the body (§02): teeth, gums, mouth interior and tongue are closed solids in the detail mesh (or separate closed meshes in the same skinned GLB), weighted to the jaw and tongue chain, with their own morphs. For print, the tongue root must overlap the mouth floor so it exports as one connected solid with the jaw; a tongue-out pose checks the tongue's minimum thickness at final print size (§06 print-aware detail) and warns when the tip falls below the calibrated minimum, suggesting a thicker-tongue morph, less extension or a larger scale. Tongue-out poses enter delivery at Gate C, after closed-mouth smooth prints pass Gate B.

### Other facial controls

Ear chains for upright, folded and floppy ears; eye rotation where useful; morph targets for eyelids, lips, cheeks and nose wrinkles. Support panting, neutral and alert expressions as semantic presets. Extreme brachycephalic anatomy needs specific corrective shapes and limits. Morphs and skinning must be evaluated in the same order for preview and export.

### Texture pipeline

R10 — Generate UVs and breed-specific base color, roughness and optional normal maps; bake procedural Blender materials to portable textures. Preserve coat markings across poses. Use sRGB for base color and linear data for height/normal maps. Provide monochrome geometry preview to reveal real printable detail. Color 3MF is optional and must be tested with target slicers; STL carries no standard color or texture.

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

Store root triangle IDs, barycentric coordinates, tangent frames and deterministic seeds against the exported detail GLB's computed `topologyRevision`. Trap: the glTF exporter splits vertices at UV seams and hard normals and may reorder them (unverified), so triangle IDs in the `.blend` are not triangle IDs in the GLB; attachments generated in Blender against its own mesh will silently land on the wrong triangles. Reject stale attachments when that topology changes; the build regenerates them (§02A). For simple clumps, transfer normalized skin weights from the body. For long locks, evaluate the skinned root frame then solve guide curves with length constraints, gravity and collision. Generate solid sweeps with caps and consistent winding. Use a deterministic settle pass rather than mandatory real-time simulation. Consider pose-specific coat correctives for extreme sitting or lying poses.

### Print-aware detail

Evaluate feature dimensions in final print millimeters after export scaling, not only relative breed units. Calibrate relief depth, minimum lock diameter and gaps against actual resin prints. Example trial relief range: 0.10–0.50 mm, not a guaranteed printable limit. At small scales simplify clumps, merge adjacent cords and suppress sub-resolution features. Maintain silhouette and attachment; report excessive detail loss.

## 07 / Export and geometry processing

### Manufacturing pipeline

- Freeze the life-size pose, morphs and coat parameters. Apply morphs before skinning, then evaluate bind matrices and world transforms. Define whether requested target dimensions refer to the final outer silhouette (including coat and tongue), and verify that the final file meets that definition. On an export-only copy, uniformly scale to the selected ratio or target dimension; convert metres to millimeters exactly once.

- Generate high-resolution coat detail and displacement in the export copy, using final print dimensions for feature thickness; reconcile UV seams and normals. Bake all geometry into a common coordinate system.

- Resolve posed self-intersection (see below) before any merge step.

- Preflight every intended solid for finite coordinates, consistent winding and oriented manifoldness before Boolean processing. Merge intended intersecting closed solids using robust Boolean union — or, if gate P0s shows the named slicer slices overlapping closed shells correctly, export them as overlapping shells and skip the union for that slicer profile. If input is invalid, fail with a component-level diagnostic rather than silently trusting the Boolean. A bounded volumetric/SDF remesh is an explicitly chosen fallback for difficult valid geometry, with stated resolution, memory estimate and detail-loss warning.

- Validate finite coordinates, degenerate triangles, edge manifoldness, winding, self-intersections, disconnected components, volume and minimum feature thickness after union and after final scaling. Distinguish intentionally separate parts from errors. Compare final bounds with the requested dimensions.

- Add the base and stability features chosen in §10 (flattened paw contacts, optional plinth, hollowing and drain holes) to the scaled export copy only, never to the live rig.

### Posed self-intersection

Sitting, lying and raised-paw poses almost always drive skinned surfaces into each other (thigh into belly, elbow into chest, chin into chest). A Boolean union of separate solids cannot repair a single self-intersecting mesh, so this gets its own strategy, applied in this order:

1. **Prevent** — joint limits and breed-specific corrective morphs keep common poses (all P1 poses) from intersecting where the anatomy allows. Corrective morphs are authored in Blender against the detail mesh.
2. **Detect** — after evaluation and before export, run a self-intersection test on the evaluated detail mesh and report the regions involved.
3. **Resolve** — remesh the posed body into one closed solid with a bounded volumetric/SDF pass (stated voxel size in final print mm, memory estimate, detail-loss warning), restricted to the intersecting regions where the implementation allows. P1 uses this as its baseline for sitting poses.
4. **Accept** — only if gate P0s shows the named slicer slices self-intersecting closed shells correctly, the user may export without resolving; the export is then labelled "slicer-dependent" and records the slicer profile. Never labelled printable without one of these paths passing (R12).

- Export binary STL in millimeters by convention; 3MF with explicit units and optional supported color resources; GLB as separate rigged or baked asset. Re-import outputs for automated checks.

### Failure handling

R12 — Never label a failed union as printable. Provide diagnostics, affected components and retry options (simplified coat, lower detail, adjusted pose or separate parts). Allow cancellation and progress updates. Use memory estimates before subdivision or volumetric operations. Do not guarantee supports, drainage or successful printing solely from mesh checks.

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
tools/k9/   build, check, release commands (§02A)
breeds/     <id>/<assetRevision>/ immutable packages; breeds.json live index
assets/     gestures/ expressions/ coats/
goldens/    <id>/<pose>.json reference results (§09)
src/        engine/rig/ pose/ ik/ constraints/ coat/
            editor/ state/ viewport/ assets/ export/
wasm/       geometry/ validation/ bindings/
schemas/    breed.schema.json pose.schema.json project.schema.json
tests/      unit/ fixtures/ integration/ print/
```

### Breed package

manifest.json: schema and rig versions, breed ID, asset URLs, units (always `"m"`), expected life-size rest bounds in metres, semantic bone map, anatomical measurements, optional capabilities, joint limits, preferred bend directions, coat metadata and license. Record the source-sculpt revision (provenance only), the three revisions below, and approval (`approvedBy`, date). detail.glb: the skinned print-detail mesh with skeleton, morphs and textures. preview.glb (optional): a decimated LOD of the same mesh, same skeleton and weights. Optional height maps, masks, guide data and corrective assets. 

### Revision levels

A package carries three revisions, each computed by the build, never typed:

| Revision | What it is | Changes when |
| --- | --- | --- |
| `rigVersion` | semver of the canonical rig (§03) | bones, chains, controls or their meaning change |
| `topologyRevision` | hash of the exported detail GLB's index buffer and vertex count | the detail mesh's triangles change |
| `assetRevision` | hash of every byte in the package | anything changes (weights, textures, morph shapes, limits) |

Loading a saved project against a newer package:

- Only `assetRevision` changed: load silently.
- `topologyRevision` changed: keep the pose, regenerate the coat from its stored parameters and seed, and tell the user the coat may look different.
- A control, morph or bone the project uses is gone: list each by name; never drop one silently.
- `rigVersion` major changed: run the registered migrator, or reject with the version named.

### Illustrative manifest fragment

```json
{
  "id": "pug", "rigVersion": "1.2.0",
  "asset": "detail.glb", "preview": "preview.glb", "units": "m",
  "sourceRevision": "pug-sculpt-2",
  "topologyRevision": "t-9f3a…",
  "assetRevision": "a-41c7…",
  "coatAttachmentRevision": "t-9f3a…",
  "approvedBy": "creator", "approvedOn": "2026-12-13",
  "capabilities": ["jaw", "tongue", "tail"],
  "coat": {"type": "short", "heightMap": "fur.png"},
  "tail": {"chain": ["tail_01", "tail_02"],
           "mobility": 0.5}
}
```

Example values are illustrative, not breed anatomy specifications. Validate manifests against JSON Schema and reject incompatible assets with actionable errors. `coatAttachmentRevision` must equal `topologyRevision`; a mismatch means stale attachments and the loader rejects the coat.

### Saved project

project.json (schema `project.schema.json`): schema version, app version, breed ID with its `rigVersion`, `topologyRevision` and `assetRevision`, the pose document (§04 schema, embedded), coat type and parameters with seeds, and export settings (ratio or target dimension and axis, format, base and hollowing options). A project never stores evaluated geometry or resolved joint angles; it re-evaluates on load. Loading follows the revision-level rules above. Projects are user-downloaded files (the durable copy); the app also autosaves the open project to IndexedDB as a convenience that browsers may clear.

### Engineering discipline

Use strict TypeScript, pure solver functions, deterministic fixtures, command-based undo/redo and documented module interfaces. Keep Blender tooling and web runtime independently testable. CI should validate assets, schemas, unit tests and static deployment. Record third-party licenses and provenance.

## 09 / Verification & delivery gates

### Prototype matrix

| Breed | Tests | Enters at |
| --- | --- | --- |
| Labrador | Baseline short coat | Gate B |
| Dachshund | Extreme leg/spine proportions | Gate B |
| Pug | Short muzzle, curled tail, brachycephalic correctives | Gate C |
| Golden Retriever | Long coat | Gate E (parked until then) |
| Poodle | Curls | Gate E (parked until then) |
| Komondor | Corded coat | Gate E (parked until then) |

Begin with Labrador and Dachshund, closed mouth, in standing, sitting, lying and raised-paw poses. Mouth-open and tongue-out poses enter at Gate C; running where supported. Expand breeds only after the smooth export and pose-portability gates pass.

### Proof-of-concept gates

| Gate | Fixture and measurement | Pass condition |
| --- | --- | --- |
| P0: scale and geometry parity | Blender 100 mm cube and chain; combined morph, skin and parent-transform fixture; GLB load; STL at 1:1 and 1:10 | GLB dimensions are 0.100 m; slicer dimensions are 100 mm and 10 mm within max(0.1%, 0.02 mm); evaluated vertices and bounds match the reference within a fixture-defined numerical tolerance; orientation is correct; the loader's `__root__` carries no handedness flip. Also measures a representative detail GLB (target triangle count, full morph set, textures): file size with and without compression (Draco does not cover morph targets, meshopt may; unverified), download and parse time on the named devices. Sets a per-breed byte budget before asset production. |
| P0s: slicer overlap behaviour | Two overlapping closed cubes, one self-intersecting closed shell (a bent tube pushed into itself) and one cube with an internal void; named resin slicer; one small print | Records whether the slicer slices overlapping shells and self-intersecting shells as their filled union without repair and without hollow artefacts. The result decides, per slicer profile, whether §07 must union and resolve in the browser or may export overlapping shells. |
| P1: smooth print | Labrador and Dachshund, closed mouth; standing and sitting; browser export; re-import; named slicer; sample resin print | Sitting poses go through the §07 self-intersection path (prevent, detect, resolve; or accept only where P0s allows). No manual mesh repair in the slicer, no unintended components, no detected self-intersections unless P0s permits them, and the physical sample passes documented visual and dimensional inspection. Record orientation, supports, resin, scale and which self-intersection path was used. |
| P2: coat union and resource use | A small set of medium clumps and a dense-lock stress fixture on the named integrated-graphics machine and desktop; smooth fixture as baseline; two print scales | Every intended input solid passes preflight; output passes mesh checks and slicer import. Measured on each device: preview frame rate, peak browser and worker memory, export time, cancellation latency, output size and detail loss. Set and approve resource budgets and production triangle caps from these measurements before committing to a coat category. |
| P3: portable pose | One saved semantic pose on Labrador and Dachshund, including locked paw contact and an FK/IK edit | JSON round-trip reproduces semantic controls and targets; switching breeds preserves target intent and physical scale; neither solver silently overwrites an explicit edit. |

### Regression goldens

The gates above run once; goldens run on every change.

- Each breed has a golden per P1 pose (and per Gate C face pose once it enters): bounds, volume, component count, self-intersection count, minimum feature thickness at a reference print scale, and vertex positions compared within a tolerance against the Blender-evaluated reference.
- Goldens are evaluated headless in Node by the same evaluator the export worker uses, so they test what users export, not a copy.
- CI fails on drift beyond tolerance. Updating a golden is an explicit re-bless commit that names the reason and is reviewed.
- `k9 check <breed>` runs one breed; a change to the rig, any schema, the solver, the evaluator or the pinned Blender runs `k9 check --all`.
- Saved-project fixtures (one per rig major still loaded) are reopened on every change to prove the §08 revision rules.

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

### Delivery sequence

Gate A: calibrate Blender → GLB → Babylon → STL scale and geometry evaluation with combined morph/skin fixtures (P0), and record slicer overlap behaviour (P0s). Gate B: two smooth breeds with closed mouths, portable semantic poses, FK/IK, posed self-intersection handling, browser export, slicer re-import and a physical sample print. Gate C: facial modules (jaw, mouth interior, tongue-out poses, Pug correctives) and repeatable Blender asset packaging with measured artist repair time. Gate D: short and medium coats, input-solid preflight, measured union/resource use and physical prints. Gate E: long, curly and corded coats only where the named device and print-process budgets pass. Gate F: optional color 3MF against a named slicer and expanded breed library. Do not scale asset production until rig, schema, smooth-print and resource gates stabilize.

## 10 / Open decisions and source references

### Decisions required before implementation expands

- Rig: finalize the semantic bone map, anatomical reference frame, rest-basis conversion and FK/IK ownership rules with a canine rigging specialist. Compare analytic two-bone IK with constrained FABRIK/CCD on the two initial breeds.

- Authoring: measure the manual repair needed after landmark fitting, cage-to-detail weight transfer, topology generation and grooming. Define the coat-attachment migration policy when the detail mesh changes.

- Coat: compare skin-weighted clumps, surface attachments, guide-curve solvers and pose-specific correctives using final-scale sample prints. Keep corded coats out of the first release until density and memory tests pass.

- Export: run P0s first; if the named slicer accepts overlapping shells, in-browser union becomes optional for that profile. Otherwise compare Manifold Boolean union, volumetric/SDF remesh and a hybrid on the same valid input fixtures. Quantify detail loss, peak memory, cancellation and runtime. Decide whether a category must be simplified to remain client-side.

- Self-intersection: choose the SDF voxel size (in final print mm) and region restriction for the §07 resolve step from P1 sitting-pose measurements; decide which poses get Blender corrective morphs instead.

- Physical object: decide (a) base — none, flattened paw contacts, or an optional plinth, and how a plinth joins the paws; (b) stability — whether export checks that the centre of mass sits inside the support polygon and warns otherwise; (c) hollowing — whether resin exports above a size threshold are hollowed with a stated wall thickness and drain holes, or left solid with a warning. Default until decided: flattened paw contacts, stability warning only, no hollowing.

- Runtime: verify Babylon glTF skin/morph handling, `useRightHandedSystem` loading without root flip, gizmo integration, evaluated-geometry parity, browser worker/WASM limits and static hosting constraints with an executable fixture.

- Hosting and tooling claims (all unverified in v0.6, check before Gate A): GitHub Pages size and bandwidth limits; whether Pages serves LFS content from the deploy Action; Pages cache lifetime; whether the pinned glTF exporter splits or reorders vertices; Draco versus meshopt support for morph targets; Blender refusing to apply Decimate on meshes with shape keys; Git LFS file locking for `.blend` files. The two-repo layout and the GLB attachment rule rest on the first two and the fourth.

- Formats: verify 3MF units and optional color with named slicers, Blender Unit Scale 1.0 round-trip and export-only scaling; assess texture compression, GLB size and dependency licenses.

### Reference sources

- [Blender glTF exporter documentation](https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html)
- [glTF 2.0 specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html): metres, quaternion order, morph-before-skinning and skin data.
- [Babylon.js coordinate systems](https://doc.babylonjs.com/features/featuresDeepDive/mesh/transforms/coordinateSystems/): glTF loader handedness and root conversion.
- [Manifold library](https://github.com/elalish/manifold/wiki/Manifold-Library): oriented manifold input requirement.
- [3MF specifications](https://3mf.io/spec/) and [compatibility matrix](https://3mf.io/compatibility-matrix/): units, materials extension and reported slicer support.
- [Vite static deployment](https://vite.dev/guide/static-deploy.html)

Primary format and library behavior above is documented; application compatibility, performance, export parity and print quality remain hypotheses until the prototype gates run.
