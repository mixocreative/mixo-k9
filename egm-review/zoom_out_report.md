# Stage 5: Initial Zoom Out Review

**Target:** `TECHNICAL_SPECIFICATION.md` v0.9 (full file), read with `BUILD-PLAN.md`, `ASSET-PIPELINE.md`, `DECISIONS.md`
**Standard:** `zoom-out-standard.md` | **Reviewer:** `egm-zoom-out` | **Result:** 2 Blockers, 8 Major, 5 Nits

## Blockers

### B1. No thin first slice and no MVP cut line
* **Scope:** Executive summary; R19–R23; §04B; BUILD-PLAN Gate B.
* **Discrepancy:** Gate B (the first proof that a posed dog prints) also requires the whole guided flow, fit, belly, markings, region colours, flat collar, Rotate/Drag posing, SDF self-intersection resolve, resin + FDM profiles, save/reopen/autosave, in three languages. Every breed also needs 3 fit morphs with fitted joints, all ear/tail shapes, ~15 region masks, a rest-position map, a fixed-features texture, print UVs and correctives. No requirement is marked as later.
* **Recommendation:** Add a "first release" column to the requirements table. Thin Gate B to one breed, presets only, resin STL, base colour, English. Measure creator hours per breed there before committing to eight (O-AUTHOR is due at Gate C, after the list freezes before Gate B — backwards). Give fit, markings, collar and FDM their own gates.

### B2. Root problem missing: who the user is and how they get a print
* **Scope:** Executive summary; Non-goals.
* **Discrepancy:** "Any dog owner" is the user, but the output is a resin/FDM/Mimaki file; most owners own none, almost nobody owns a Mimaki. Not stated: whether owners print themselves, whether the creator prints and sells, or whether files go to a print service.
* **Recommendation:** Add a context section (target user, distribution/business model, who operates each printer) and re-derive R19 from it. If the creator prints, most of the manufacturing pipeline belongs on the creator's machine, not in every browser.

## Major

### M1. Full-colour pipeline is the most speculative and expensive part, for the rarest printer
* **Scope:** §07 "Full colour is transferred last"; §05; D-COLOURXFER-1; P4.
* **Recommendation:** First test whether Mimaki's preparation software accepts overlapping textured shells (a P0s for colour); if yes, export body, collar and tag as separate shells with original UVs and drop the in-browser re-unwrap. If the creator runs the Mimaki (B2), bake colour offline in Blender.

### M2. Manual posing is too heavy for a fool-proof consumer flow
* **Scope:** R02, R08, §03 pose solver, §04, posing commands, P3.
* **Recommendation:** First release ships pose presets plus semantic sliders (head turn, tail, ears, jaw), with analytic two-bone IK for paw contact inside presets. Defer Rotate joints, Drag paws, P3 and the FK/IK ownership contract; this shrinks the Gate B rig contract.

### M3. Retention and reopen machinery contradicts its own fidelity promise; binaries bloat the repo
* **Scope:** §01 Deployment; §08 Revision levels and Reopening; D-RETAIN-1; D-REOPEN-1.
* **Discrepancy:** Old revisions are kept for reopening, but the promise is only "same pose, current engine". Committing every package grows git history without bound; the size check sees only the working tree.
* **Recommendation:** Always open on the live revision with a notice when `assetRevision` differs; keep the missing-control and topology cases; drop retention and the dropped-revision case. Keep content-addressed folders for cache-busting only. Publish packages as a CI-built Pages artifact or Release assets, not committed binaries.

### M4. Gate 0 builds guards before the existential risks are tested
* **Scope:** BUILD-PLAN Gate 0; §04A guards; §11.
* **Recommendation:** Run Gate A calibration first or alongside a minimal Gate 0 (subpath deploy, import-scan guard, fixture breed). Add each UI guard when the UI it guards exists. English only until strings stabilise, locale structure in place.

### M5. §06 designs coat types no launch breed uses; BUILD-PLAN contradicts DECISIONS
* **Scope:** §06 coat strategies; BUILD-PLAN prototype matrix.
* **Discrepancy:** D-COATSHAPE-1 ships Golden, Poodle, Pomeranian with sculpted silhouettes and O-BREEDS has no Komondor, yet the matrix still parks Golden and Poodle at Gate E and lists Komondor.
* **Recommendation:** Keep §06 to the module interface plus short/medium relief; move long, curly and corded strategies to a future note; fix the matrix.

### M6. Painting carries heavy persistence for a feature under "More"
* **Scope:** §04B Colour item 4 and paint persistence; project schema; D-COLOUR-1.
* **Recommendation:** Cut paint from first release (region colours cover the stated cases). If kept, store paint for the current breed only and clear it on breed switch with an undoable confirm.

### M7. The spec mixes contracts with library traps and code conventions
* **Scope:** §03 `__root__` trap; §04A camera/gizmo traps and role names; §11 function list, `data-ui` format, log length, storage keys, size debt; §07 function signature; §08A command names.
* **Recommendation:** Keep boundaries, data contracts and acceptance tests in the spec; move library traps to O-TOOLS/START-HERE and naming/logging conventions to START-HERE.

### M8. Per-change verification matrix is likely unaffordable in CI
* **Scope:** §09 goldens; T13; T14.
* **Recommendation:** Per-change goldens run the evaluator only (bounds, vertices); the full export matrix runs at release. State this in §09.

## Nits

* **N1.** CJK outline font for tag text is a multi-megabyte bundle (§04B Tag): launch Latin + digits, or subset at build.
* **N2.** Web Lock autosave and read-only second tab is more than needed (§08): last-writer-wins plus the recovery prompt.
* **N3.** "If nothing is close, the app says so" has no mechanism (§04B): define it or delete it.
* **N4.** Textured 3MF beyond Mimaki is speculative (T09, Gate F): remove until a named need exists.
* **N5.** Rust/WASM line and `wasm/` folder are speculative (§01, §08): add when the first wasm dependency is chosen; prefer existing packages.

*Not checked by the reviewer: external library claims (O-TOOLS). No code exists to search for reuse.*
