# Stage 6: Comprehension Test

**Target:** FeatureRange `TECHNICAL_SPECIFICATION.md` (whole); DetailedRange `BUILD-PLAN.md`, `ASSET-PIPELINE.md` (whole); background `DECISIONS.md`
**Standard:** `re-implementation-standard.md` | **Reviewer:** `egm-comprehension` | **Result:** does not yet pass — 2 Blockers, 17 Major, 13 Nits

Clear and testable already: pipeline order, revision levels, reopening rules, worker protocol, trap notes. The gaps sit in the v0.8–v0.9 customisation layer and in hand-offs between documents.

## Blockers

### B1. `slicerProfile` and the "Accept" path cannot be built
* **Scope:** Spec §07 manufacturing pipeline (last bullet), posed self-intersection step 4; §04A guided flow.
* **Discrepancy:** `decideExportLabel(report, printProfile, slicerProfile)` needs a slicer profile that is never defined (fields, storage, how P0s results become one). No control, command or `ExportSnapshot` field lets the user name a slicer or choose Accept. The §07 profile bullet reads as a one-argument call.
* **Recommendation:** Define `SlicerProfile` (id, P0s outcomes for overlap and self-intersection, source); say where it lives; add it to `ExportSnapshot` and export settings; name the `export.setup` control and its command.

### B2. The colour composition algorithm is unspecified but due at Gate B
* **Scope:** Spec §04B Colour; §05 texture pipeline.
* **Discrepancy:** A reader must guess: how soft masks blend across layers; what "lighter belly" and the lightness slider do numerically and in which colour space; which regions and slots each markings preset fills (no preset table); the noise/PRNG for spotted, merle and brindle (without it a seed does not reproduce); how paint avoids adjacent limbs.
* **Recommendation:** State the blend rule, colour space and belly/lightness formulas in §04B; put preset → region/slot definitions in `look-<ver>.json`; name the pattern generator and seed contract; name the paint-containment mechanism.

## Major

* **M1. Fit is not placed in the evaluation order** (§01, §04, §04B). Extend the order to "fit morphs + correctives → skinning with fitted binds → Size scale → …". Define how a fit value maps to morph weight and joint position (one signed morph or two; linear interpolation; inverse binds recomputed per frame or on commit).
* **M2. Size on breed switch** (§04B). Size is an absolute shoulder height; say whether it carries over or resets, and give the default and range.
* **M3. Prototype matrix contradicts the launch set** (BUILD-PLAN vs §04B, D-COATSHAPE-1). Golden and Poodle parked at Gate E; "Poodle" vs "Toy Poodle"; Komondor listed. Split the matrix into launch breeds and procedural-coat fixtures.
* **M4. "Qualified default size" has no value or home** (R23, T13, Gate B). Name the file/field and the default export scale.
* **M5. `topologyRevision` byte recipe is under-specified** (§08). Python and TypeScript must hash identically: give serialisation, primitive order, one hash or many. Add `coatAttachmentRevision` to the manifest field list.
* **M6. `breeds.json` identifiers and pruning are ambiguous** (§01, §08, ASSET step 7). Full sha256 or `rev12`? Does exceeding the budget fail the release or prune, and who prunes?
* **M7. Pose layering is deferred without a placeholder** (§04, §03). Channel masks and precedence are undefined; `layers` semantics are unclear. Define them now or mark `composePose` blocked until the rig contract.
* **M8. 0.x versions on load** (§03, §08). State the pre-1.0 rule (e.g. every minor counts as major).
* **M9. Commands do not cover every action** (§08A). Missing: revision update, belly toggle, Shuffle, print method, erase, ear/tail choice. Add `updateRevision`; consider `setBaseColour` instead of `setCoatColour`.
* **M10. Paint vs undo contradiction** (§04B vs §08A). Say what "independent of undo" means (likely: undoing a breed switch never deletes parked paint).
* **M11. Golden reference source is unnamed** (§09, ASSET step 2). Add the Blender-evaluated reference to `k9 build` outputs with its `goldens/` path; define the reference print scale; clarify Gate 0's cube golden.
* **M12. Tolerances are pointed at but never named.** §07 points to BUILD-PLAN, BUILD-PLAN points to `limits.ts`, and no name or number appears. List the tolerance identifiers now, values TBD.
* **M13. Validator rest bounds compare the build with itself** (ASSET step 3). Name an independent source (e.g. `landmarks.json`).
* **M14. Contracts depend on material outside the repo.** mixo-app-style classes, `locale.ts`, wordmark script; human-code scripts with no repo URL; START-HERE (glossary) not yet written, so "stage walk", "capability notice", "acceptance coupons", "goldens", "qualified", "painting-layout revision" are undefined. Link both skills by repo and commit; add a minimal glossary now.
* **M15. "Painting-layout revision" is undefined** (§04B, §08). Not in the revision table or manifest; no computation or change rule.
* **M16. `look-<ver>.json` is incompletely specified.** Owning repo; whether packages and projects record its version; region ids live only in ASSET-PIPELINE; "mask" is both a region and a preset; "rest-bone offsets" vs "fitted rest-joint positions"; `collarEmbedMm` and the collar position slider have no home, units or range.
* **M17. Mixed-breed filter data is missing** (§04B). Size, ear-type and coat-length metadata are absent from the manifest; "nothing is close" has no rule.

## Nits

* **N1.** The look is "due before Gate 0" (§04A) and also a Gate 0 deliverable (BUILD-PLAN).
* **N2.** Manifest prose lists region masks twice and omits the lighter-belly default flag ASSET-PIPELINE requires.
* **N3.** Example manifest references `fur.png` but omits it from `files`.
* **N4.** Resin/FDM output says "binary STL; 3MF" while O-FORMATS says STL; is 3MF in Gate B?
* **N5.** `start(snapshot, settings)` passes export settings twice; how the worker obtains a "referenced, not copied" package is unstated.
* **N6.** Which wins when a project's `printProfile` differs from the remembered preference.
* **N7.** State the label mapping once ("Slicer-dependent" ↔ `slicerDependent`).
* **N8.** Section numbers jump §09 → §11; T11 is listed after T14.
* **N9.** "Two mixed corners per breed" does not say which.
* **N10.** Each build makes a new `<rev12>` folder; which one does the dev server reload?
* **N11.** How the build detects a "hand-edited" stage.
* **N12.** `appVersions` (plural) in `decideProjectLoad` is unexplained.
* **N13.** Where the stage walk's baseline check count is stored.

*Not checked by the reviewer: design soundness (out of lens), external claims, the skill folders.*
