# Stage 8: Intermediate Zoom Out (the plan)

**Target:** `BUILD-PLAN.md`, `ASSET-PIPELINE.md` (whole) | **Standard:** `zoom-out-standard.md` | **Reviewer:** `egm-zoom-out` | **Result:** changes required — 2 Blockers, 8 Major, 5 Nits

Earlier findings that bear on the plan and are still open (not repeated here): stage 5 B1, M4, M5; structural M9; comprehension M3, M4, N1.

## Blockers

### B1. No printed dog until most of the browser app exists
* **Scope:** BUILD-PLAN Gates A → B; ASSET-PIPELINE authoring stages.
* **Discrepancy:** The first real print comes at Gate B, behind the full guided flow, save, autosave and three languages. The biggest unknowns need no browser:
  * the sculpt surviving the rig
  * sit and lie self-intersection and the voxel resolve
  * real slicer behaviour on a real dog
  * creator hours per breed

  Blender can answer all four in days.
* **Recommendation:** Add **Gate A2: Blender-only print**:
  1. Labrador sculpt.
  2. Rig with an existing quadruped rig.
  3. Pose standing and sitting.
  4. Voxel remesh, then check with the 3D Print Toolbox.
  5. Export STL, slice, and print on resin.
  6. Record the hours.

  Its outputs feed O-AUTHOR before the O-BREEDS freeze, and O-SELF. The `.blend` becomes the Gate B asset.

### B2. Launch waits behind the most speculative gate, which has no pass condition
* **Scope:** Gates D, E, F; prototype matrix.
* **Discrepancy:** Gate F (launch) comes after Gate E (procedural long, curly and corded coats), yet D-COATSHAPE-1 means launch needs neither D nor E. Gate E has no test or threshold, so it can never pass.
* **Recommendation:** Reorder to 0 → A → A2 → B → C → launch. D and E become post-launch coat upgrades with their own pass tables; give E a test table or delete it until O-COAT.

## Major

* **M1. Gate B builds colour that no Gate B test checks.** Gate B prints are single-material, and colour first reaches a print at P4. Gate B ships base colour only, or none. Markings, belly, region colours and the validator's mask/rest-map requirements move to the colour gate.
* **M2. ASSET-PIPELINE builds team and coat machinery for one creator.** LFS locking, hand-edit protection, numbered backups, coat-attachment regeneration, preview-LOD morph transfer, diff-showing hot reload — all on Gate B's critical path. Define Gate B's pipeline as:
  * `blender -b --python build.py` → GLB + manifest + hashes
  * the validator
  * goldens
  * a manual copy into `breeds/`

  Each other item moves to the gate whose test needs it. The one-minute loop becomes a goal, not a requirement.
* **M3. Existing tools remove whole steps.** *Each needs verifying on the Gate A fixture and recording in O-TOOLS.*
  * **gltfpack (meshoptimizer):** simplifies a skinned, morphed GLB while keeping existing vertices, weights and morph deltas, and compresses morphs. It replaces the custom LOD morph transfer and helps parity (stage 7 design B1).
  * **glTF-Transform:** computes `topologyRevision` in TS only, which removes the cross-language hash.
  * **Khronos glTF-Validator:** runs in CI as the first validation step.
  * **Rigify quadruped metarigs or Auto-Rig Pro (dog presets):** evaluate before writing a landmark-fitting script or commissioning O-RIG.
  * **Robust Weight Transfer:** handles the cage-to-detail weight transfer.
  * **Blender 3D Print Toolbox:** manifold, intersection and thickness checks inside Blender.
  * **Manifold `levelSet`:** an existing SDF mesher to try first for O-SELF/O-EXPORT.
* **M4. The environment table blocks Gate A on items Gate A doesn't use** (Mimaki, FDM, Dachshund, devices, browser matrix). Add a "needed by" column; only the resin slicer, printer and resin, the Blender/exporter pin and the CI runner block Gate A.
* **M5. P0 sets the byte budget from a GLB that can't exist at Gate A** (the full morph set is authored at Gate B). Keep the compression comparison; set the budget from the first real Labrador package; label the P0 figure provisional.
* **M6. "Verify every O-TOOLS claim" at Gate A mixes unrelated claims, some already documented.** Gate A verifies the exporter, units, handedness, deploy and compression. UI claims move to their gates. Documented facts (blender `-b --python`, shape-key modifier refusal, Draco skipping morphs, `git lfs lock`) are marked known, with the source cited.
* **M7. Gate C bundles two unrelated tracks, and the Mimaki probe comes too late.** Add **P0c** to Gate A:
  * a textured cube and two overlapping textured shells
  * in OBJ+MTL and 3MF
  * through the Mimaki preparation software, with one small print.

  This settles O-MIMAKI early and may remove the re-unwrap step. Split Gate C into Face and Full colour.
* **M8. R16 requires Safari, but no Mac is named.** Playwright WebKit on Windows is not Safari. Name the Mac, or narrow R16 to Chromium + Firefox with Safari best-effort.

## Nits

1. The P1 pose set is defined three ways; list it once.
2. Qualified sizes are "decided before Gate B" but need Gate B prints; make them a Gate B output.
3. P0, P2 and P4 set or judge thresholds from their own results; label them measurement gates.
4. Budget due gate: spec says Gate 0, BUILD-PLAN says P0; pick one.
5. Gate A's breed-switch test has no breeds; say "two differently scaled fixture rigs".

*Not run: no tool was executed to confirm the M3/M6 reuse claims.*
