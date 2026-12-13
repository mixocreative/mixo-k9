# EGM Review — Consolidated Report

**Target:** mixo-k9 spec v0.9 (`TECHNICAL_SPECIFICATION.md`) and plan (`BUILD-PLAN.md`, `ASSET-PIPELINE.md`), with `DECISIONS.md`
**Date:** 2026-12-13 | **Mode:** consolidated, all rubrics | **Stages run:** 5 zoom-out, 6 comprehension, 7 design + structural + style, 8 plan zoom-out, 9 readiness

**Verdict: not ready to build.** Nothing in the review says the product idea is wrong. The spec is detailed and mostly coherent. The problems are:
- **Scope:** too much ships before the first print.
- **Untested core assumptions:** the mesh, memory and hosting design has not been checked against real numbers.
- **Loose ends:** a builder would still have to invent formats and pick tools.

| Stage | Blockers | Major | Nits | Report |
| --- | --- | --- | --- | --- |
| 5 Zoom-out (spec) | 2 | 8 | 5 | `zoom_out_report.md` |
| 6 Comprehension | 2 | 17 | 13 | `comprehension_report.md` |
| 7 Design | 3 | 10 | 4 | `stage7_design.md` |
| 7 Structural | 0 | 9 | 11 | `stage7_structural.md` |
| 7 Style | 0 | 11 | 17 | `stage7_style.md` |
| 8 Zoom-out (plan) | 2 | 8 | 5 | `stage8_zoom_out_plan.md` |
| 9 Readiness | 7 | 9 | 3 | `stage9_readiness.md` |

After merging duplicates, the blockers fall into **eight themes**. Fix these and most of the Majors close with them.

---

## Owner decisions first (nobody else can make these)

1. **Who prints, and how a dog owner gets a physical dog** (stage 5 B2). Three options:
   - Owners print at home.
   - You print and sell.
   - Files go to a print service.

   The answer decides whether FDM support and the in-browser Mimaki colour bake are core or speculative. If you run the Mimaki, colour can be baked offline in Blender.
2. **What the first release contains** (stage 5 B1, stage 8 B2). The reviewers agree on a much thinner first launch:
   - presets and simple sliders rather than joint-by-joint posing;
   - region colours rather than painting;
   - the procedural coat gates moved after launch.
3. **D-UI-1, Flat or Industrial** (stage 9 G0-B3). This blocks Gate 0.
4. **The environment rows Gate A needs** (stage 9 GA-B1): Blender pin, resin slicer, printer and resin.
5. **Safari**: name a Mac, or make Safari best-effort (stage 8 M8).
6. **The four recommendations** awaiting you in DECISIONS (D-FIT-1, D-COLOUR-1, D-ACC-1, D-PRINTSEL-1). The review argues for trimming D-COLOUR-1 (cut paint) and D-PRINTSEL-1 (the "printable" label must not depend on your own slicer).

## Blocker themes

### T1. First print comes far too late (stage 5 B1; stage 8 B1, B2; stage 9 G0-B2)
- **Problem:** The first real dog prints at Gate B, behind the whole guided flow, save, autosave and three languages. Meanwhile:
  - Gate 0 already needs Gate A's evaluator.
  - Launch waits behind a coat gate (E) that has no pass test.
- **Fix:** Reorder the gates:
  - Gate 0 is minimal: deploy, import guard and toolchain.
  - Gate A is calibration and includes the cube golden.
  - A new **Gate A2: Blender-only print** comes next: sculpt, rig, pose standing and sitting, remesh, check, print on resin, and record the hours.
  - Gate B is one breed, presets, resin STL and base colour.
  - Then Gate C, then launch.
  - Coat gates D and E come after launch.
- Measure hours per breed (O-AUTHOR) before freezing the eight breeds.

### T2. Screen mesh ≠ print mesh (stage 7 design B1)
- **Problem:** The preview is a decimated copy with different vertices, so preview-vs-export parity can't be tested, and the collar, paint and region picking have no defined mesh.
- **Fix:**
  - Store collar and paint on detail-surface coordinates and project them onto the preview for display.
  - Use **gltfpack** for the preview LOD. It keeps a subset of the original vertices with their weights and morphs (stage 8 M3), which makes parity checkable.

### T3. Package size vs the 1 GB Pages cap (stage 7 design B3; stage 5 M3; design M3; stage 8 M5)
- **Problem:** At about 12 MB per dense morph, the print-detail mesh with every fit, ear, tail and face morph likely blows the roughly 29 MB per-package share. Retention then collapses, and Pages bandwidth caps traffic.
- **Fix:** Decide before sculpting. The two candidates:
  - a mid-resolution runtime mesh plus a displacement map applied at export;
  - assets on an object store or CDN with immutable caching (still no backend).
- Drop the "keep two old revisions" retention: always open on the live revision, with a notice. Set the byte budget from the first real Labrador, not a synthetic GLB.

### T4. Sit and lie poses may crash the tab (stage 7 design B2)
- **Problem:** A whole-body voxel fix at print resolution exceeds wasm memory.
- **Fix:** Before Gate B, test in Blender at Gate A2:
  - a bounded narrow-band remesh (try Manifold `levelSet` first);
  - sit and lie as corrective rest shapes;
  - the body as overlapping limb and torso shells.

  Record the result in DECISIONS.

### T5. "Printable" depends on your slicer (comprehension B1; design M4)
- **Problem:** `slicerProfile` is undefined and users never choose one.
- **Fix:** "Printable" requires the in-browser union to pass, independent of slicer. Overlapping-shell output becomes an opt-in for named slicers. Results say "calibrated on <your printer/resin>".

### T6. Colour composition is unspecified, and painting is fragile (comprehension B2; design M5, M6; stage 5 M6; stage 8 M1)
- **Problem:**
  - There is no blend rule, colour space, belly or lightness formula, preset → region table, or seeded pattern algorithm.
  - Rest-space paint dabs bleed between nearby body parts.
  - The colour-transfer decision rests on a false premise: Manifold *does* carry UVs through Booleans.
- **Fix:**
  - Specify the composition in `look-<ver>.json`.
  - Cut paint from the first release.
  - Keep the original UVs on surviving faces and re-unwrap only new faces.
  - Correct D-COLOURXFER-1.
  - Move colour features to the gate that prints colour (P4).
  - Test the Mimaki early with a textured cube (P0c in Gate A).

### T7. A builder would have to invent formats and pick tools (stage 9 G0-B1, G0-B4, GA-B2, GA-B3; comprehension M5, M11, M12)
**Fix:**
- A Toolchain table with versions pinned.
- The Gate 0 schema list.
- The rig 0.1.0 scope (fixture bones only) and its meta-schema.
- A home for fixtures and their generator scripts.
- Named tolerances with values.
- Signatures for `evaluateGeometry`, the STL writer and the validator.
- A single TypeScript `topologyRevision` via glTF-Transform.
- A Gate A report file.

### T8. Missing standard sections and duplicated rules (structural M2, M3, M5, M6; design M10; style M3–M6, M10)
**Fix:**
- Add §10 Risks & mitigations, including **untrusted `project.json` input** (size, depth and dab limits).
- Add D-STACK alternatives (Babylon, React, Vite, Manifold, Pages vs object store).
- Add a Terms table.
- One definition each for "authored rest" vs "fitted rest", "print profile", and "step" vs "stage".
- State each rule once and point to it elsewhere.

## Notable Majors not covered above
- **App and asset compatibility** (design M2): `breeds.json` entries carry `rigVersion` and a minimum app version; catch chunk-load failures and prompt a reload.
- **Migration for a keepsake product** (design M8): chain migrators, and define "public release" as the first deploy that offers Save.
- **Coat silhouette upgrade** (design M7): sculpt the coat as a separate closed shell now, or ship the upgrade as a new package id.
- **`look-<ver>.json` coupling** (design M9): make region masks optional per breed, and say plainly that new accessory types are code releases.
- **ASSET-PIPELINE over-build** (stage 8 M2): defer LFS locking, hand-edit tracking and coat-attachment regeneration until something needs them.
- **Existing tools** (stage 8 M3, unverified): gltfpack, glTF-Transform, Khronos glTF-Validator, Rigify or Auto-Rig Pro, Robust Weight Transfer, 3D Print Toolbox, Manifold `levelSet`.
- **Prototype matrix contradicts v0.9** (flagged by four reviewers): rebuild it around the eight launch breeds.
- **Spec carries process and history** (stage 5 M7, structural M4): move library traps and conventions to START-HERE or O-TOOLS, and history to DECISIONS.

## Suggested order of work
1. Owner answers decisions 1–5 above.
2. Spec v0.10:
   - apply T1, T5, T6 and T8 to the documents;
   - correct D-COLOURXFER-1;
   - rebuild the prototype matrix;
   - fix the broken references.
3. Plan v0.10: the new gate order with Gate A2 and P0c, the Toolchain table, and the Gate 0 and Gate A readiness fixes (stage 9 minimum list).
4. Gate A and A2 settle T2, T3 and T4 with measurements before any sculpting at scale.

*Not verified by any reviewer: external tool claims (marked for O-TOOLS), size and memory estimates (reviewer arithmetic, P0/P2 to confirm), CI, Blender or Pages availability.*
