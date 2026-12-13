# mixo-k9: Decisions

What was decided and why, so nobody "fixes" a deliberate choice; and what is still open, with the gate it must be settled by and the default used until then. Contracts live in [TECHNICAL_SPECIFICATION.md](TECHNICAL_SPECIFICATION.md) (cited as §NN), gates in [BUILD-PLAN.md](BUILD-PLAN.md).

## Decided

Each entry: decision, reason, rejected options. Decided by the owner on 2026-12-13 unless noted; "debate" means settled between two independent reviews (Codex gpt-6-astra and Claude Fable) and accepted by the owner's request to adopt the converged result.

| Id | Decision | Why | Rejected |
| --- | --- | --- | --- |
| D-MESH-1 | One skinned detail mesh ships; the cage is an authoring aid only (spec §02, ASSET-PIPELINE). | glTF cannot express a cage-to-detail binding; a browser binding would be a large unscoped job. | Runtime cage binding; four separately versioned topologies. |
| D-UNIT-1 | Blender Unit Scale 1.0 (metres), millimetre display (§03A). | Unit Scale 0.001 risks a 1000× exporter error; with 1.0 there is no conversion anywhere. | Unit Scale 0.001 with conversion. |
| D-SELF-1 | Posed self-intersection: prevent → detect → resolve → accept only where P0s allows (§07). | Boolean union cannot repair one self-intersecting mesh; sitting poses always intersect. | Trusting the slicer by default; union only. |
| D-UNION-1 | P0s decides per slicer profile whether the browser must union (§07). | Many resin slicers may union overlapping shells themselves (unverified); skipping union saves memory and code. | Mandatory in-browser union. |
| D-REV-1 | `assetRevision` = sha256 of `manifest.json`; the manifest lists payload hashes; approval lives in `breeds.json` (§08). Debate. | No canonicaliser needed; approving never changes package bytes; no hash that depends on itself. | Hash of all package bytes including the manifest (circular); canonical sorted inventory (needs a canonicaliser). |
| D-REOPEN-1 | Reopen the saved revision if deployed, else the live one with a notice before the first edit; the promise is "same pose, current engine" (§08). Debate. | Never swap silently; but Pages holds one app build and 1 GB, so exact reproduction is not possible. | Silent load on asset-only change (v0.6); keeping every revision for a support period (unbounded against 1 GB). |
| D-RETAIN-1 | Retain live + two previous revisions per breed, bounded by a `breeds/` size budget (§01). Debate. | Size is the real limit on Pages; time-based retention can break the 1 GB cap. | 90-day retention; unbounded retention. |
| D-IDS-1 | Stage and mode ids use screen words: `pose.rotate`, `pose.drag` (§11). Debate. | A person reads "Rotate joints" on screen and should find `pose.rotate` without a lookup; ids appear in `data-ui`, logs and folders. | `edit.pose.fk` / `edit.pose.ik` (the `edit.` prefix carries nothing; FK/IK need a lookup). |
| D-RIG-1 | `rig-0.1.0.json` at Gate A; full rig contract at Gate B entry; rig stays 0.x until first public release (§03). Debate. | P0 fixtures need bones and frame; controls and limits should learn from calibration; 0.x owes no migrators. | Freezing 1.0.0 at Gate A. |
| D-EVAL-1 | `evaluateGeometry` (plain TS) is the reference; Babylon may GPU-skin the preview, checked against it (§01). Debate. | One source of truth for export, goldens and print; preview speed stays Babylon's. | Babylon as the evaluator; forbidding GPU skinning. |
| D-SCALE-1 | Target dimension is measured on the posed body without coat or base; coat and base come after scale (§07). Debate. | Removes any need to iterate scale against coat growth. | Including coat in the target and converging iteratively. |
| D-CANCEL-1 | Cancel = terminate the worker and start a fresh one (§08A). Debate. | Nothing to acknowledge; no half-cancelled state. | A cancel message with acknowledgement. |
| D-DOCS-1 | Four documents now (spec, build plan, decisions, asset pipeline); START-HERE at Gate 0; no ADR folder; handoff in project memory, not the repo. Debate. | Smallest split that separates contracts, order and reasons; one handoff copy. | ADR per decision; repo HANDOFF file. |
| D-PROFILE-1 | Three print profiles: resin, FDM, full-colour Mimaki; each has its own limits, checks and formats (§07). Owner, 2026-12-13. | The owner prints on all three; one set of limits would be wrong for at least two. | One generic "printable" check. |
| D-COLOURXFER-1 | Full colour is transferred last: the final mesh is unwrapped into a new atlas and each texel samples the posed pre-merge surface of its own component (§07). Debate. | Remeshing, union, collar and base have no breed UVs; vertex colour would need ~2 million vertices on a 100 mm dog to hold marking edges at 0.1 mm. | Vertex colour as default; carrying UVs through Booleans. |
| D-COATSHAPE-1 | Long and curly breeds ship with their coat silhouette sculpted in; procedural relief and locks are a later upgrade (§04B, §06). Debate. | The most-owned small breeds would otherwise wait for Gates D/E. | Holding those breeds until their coat gate. |
| D-TOKENS-1 | Contrast is guarded by hash-matching copied tokens, plus contrast checks only on k9's own palette roles (§04A). Debate. | The skill owns token contrast; re-measuring copied values duplicates it. | Re-measuring every token in this repo. |

## Recommended, awaiting the owner

Settled by the final Fable–Astra debate (v0.9) against the owner's "fool-proof, don't over-complicate" brief. They define what users see, so they become Decided only when the owner accepts them.

| Id | Recommendation | Why | Rejected |
| --- | --- | --- | --- |
| D-FIT-1 | Mixed breeds start from the nearest of eight launch breeds (list filtered by size, ears, coat length) plus fit: build, legs, muzzle, ear and tail shapes, and Size as a uniform scale under More. No free sculpting, no photo-to-model; a reference photo is session-only (§04B). | Fit as rest anatomy on one topology keeps coat, regions and paint attached; the filtered list replaces a separate mixed-breed picker. | Separate mixed-breed models; a mixed-breed wizard; swappable body parts; a Size morph. |
| D-COLOUR-1 | Colour layers: base colour + lighter belly → markings preset → region colours ("tap an area") → paint → fixed features; patterns and paint in rest space; paint stored per breed and kept inactive on breed switch (§04B). | One tap gives a correct dog; region taps cover white chests and socks without brush skill; rest space removes seam breaks. | Paint-only colouring; per-breed marking textures; a marking-combination editor; paint symmetry. |
| D-ACC-1 | Collars at launch: none, flat, rolled; lofted from the fitted neck, skin-weighted from the neck, embedded to fuse; tag fused to collar and chest; too-small text fails with one-tap fixes (§04B). | Prints connected on every breed and pose; chain and bandana need their own print tests first. | Chain and bandana at launch; one-bone rigid binding; silently dropping text. |
| D-PRINTSEL-1 | Print method shown in the footer from the start, never a forced first-run question; Export asks only if unset; resin/FDM users keep colour as a painting guide (§04A). | Users learn early what their printer can do, without a blocking questionnaire. | First-run prompt with "Not sure" defaulting to resin; choosing at Export only. |

## Open

Each entry: what must be decided, the gate it blocks, and the default until then.

| Id | Decide | Due | Default until decided |
| --- | --- | --- | --- |
| D-UI-1 | Flat or Industrial look, and which colour schemes ship (light, dark, both). | Gate 0 | None: blocks Gate 0 UI. |
| O-ENV | Fill the BUILD-PLAN environment table (slicer, printer, resin, devices, sculpts and licences, Blender pin). | Gate A | None: blocks Gate A. |
| O-TOOLS | Verify each unverified claim: Pages bandwidth, LFS content on Pages via the deploy Action, Pages cache lifetime, exporter vertex splitting/reordering, Draco vs meshopt for morph targets, Decimate with shape keys, Git LFS locking for `.blend`, Babylon right-handed loading, ArcRotateCamera right-drag pan, Babylon gizmo colours, headless WebGL on CI. The two-repo layout and the GLB attachment rule rest on the LFS, Pages-limit and exporter claims. | Gate A (WebGL on CI: Gate 0) | Designs as written. |
| O-RIG | Semantic bone map, anatomical frame, rest-basis conversion and FK/IK ownership, reviewed by a canine rigging specialist; analytic two-bone IK vs constrained FABRIK/CCD on the two initial breeds. | Gate B entry | `rig-0.1.0.json` from Gate A. |
| O-AUTHOR | Manual repair time after landmark fitting, weight transfer, topology generation and grooming; coat-attachment migration policy when the detail mesh changes. | Gate C | Always regenerate attachments. |
| O-COAT | Skin-weighted clumps vs surface attachments vs guide-curve solvers vs pose-specific correctives, by final-scale sample prints. Corded coats stay out of the first release until density and memory tests pass. | Gate D | Short and medium only. |
| O-EXPORT | If P0s shows union is required: Manifold union vs volumetric/SDF remesh vs hybrid on the same valid fixtures (detail loss, peak memory, cancellation, runtime); whether a category must be simplified to stay client-side. | Gate B | Manifold union. |
| O-SELF | SDF voxel size (final print mm) and region restriction for the resolve step, from P1 sitting poses; which poses get Blender corrective morphs instead. | Gate B | Whole-body resolve. |
| O-OBJECT | (a) Base: none, flattened paw contacts, or optional plinth and how it joins the paws; (b) stability: centre-of-mass check and warning; (c) hollowing: wall thickness and drain holes above a size threshold, or solid with a warning. | Gate B | Flattened paw contacts, stability warning only, no hollowing. |
| O-BREEDS | Confirm the eight launch breeds — Labrador, Golden Retriever, Dachshund, Pug, Chihuahua, Shiba Inu, Toy Poodle, Pomeranian — chosen as shape archetypes, and whether to stretch to 10–12 once O-AUTHOR measures hours per breed. Popularity in the target markets is unverified. | Before Gate B | These eight. |
| O-MIMAKI | Which textured bundle the Mimaki preparation software handles best (Mimaki lists OBJ, VRML and 3MF — verified from its published specification; texture handling, units and colour fidelity unverified), and the usable texture DPI. | Gate C (P4) | OBJ + MTL + PNG atlas. |
| O-FDM | FDM minimum feature, relief and text sizes, and whether a base is always added or only offered. | Gate B | 0.8 mm features, 0.4 mm relief, base always on. |
| O-FORMATS | 3MF units with the named slicers; texture compression; GLB size; dependency licences. | Gate A (units); Gate F (textured 3MF beyond Mimaki) | STL for resin and FDM. |

## History

v0.9 (2026-12-13): final Fable–Astra debate applied — colour atlas baked after geometry processing; rest-space patterns and per-breed paint; fit as rest anatomy with recomputed inverse binds and Size as uniform scale; eight archetype breeds with sculpted coat silhouettes; region colours; collars none/flat/rolled; print method visible from the start; `look-<ver>.json` as the one list of customisation ids; T13 split into geometry and colour; P1f and P4 with acceptance coupons and separate warning fixtures; four recommendations awaiting the owner.

v0.8 (2026-12-13): owner's product brief added — resin, FDM and full-colour Mimaki print profiles (R19); breed coverage and fit controls for mixed breeds (R20); three-layer colouring with markings on named regions (R21); collars and name tags (R22); the fool-proof guided flow (R23); P1f and P4 prints; O-BREEDS, O-MIMAKI, O-FDM.

v0.7 (2026-12-13): split into four documents after the Codex–Fable debate; added R13–R18, §04A editor UI contract (mixo-app-style), §08A runtime contracts, §11 code organisation (human-code), reopening rules and autosave locking, manifest-hash `assetRevision`, export order (scale from body, coat after, validate the re-imported file, three result classes), Gate 0 walking skeleton, environment table, synthetic fixture breed.

v0.6: asset iteration workflow (build, validate, hot-reload preview, goldens, approve, release, rollback); three computed revision levels; coat attachments generated against the exported GLB; preview LOD with transferred morphs; pinned Blender; protection for hand repairs; rig/schema semver rules; two-repo storage, immutable packages and a live index; regression goldens; GLB byte budget in P0; diagnostic bundle and public-asset licence.

v0.5: one skinned print-detail mesh replaces the runtime cage-to-detail binding; Blender Unit Scale 1.0; posed self-intersection strategy; slicer overlap test; one requirements table; non-goals, base/stability/hollowing decisions and a project schema; P2 absorbs T08.
