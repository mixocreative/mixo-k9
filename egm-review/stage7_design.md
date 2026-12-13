# Stage 7: Critic Review — Design lens

**Target:** `TECHNICAL_SPECIFICATION.md` v0.9 (whole) | **Standard:** `feature-spec-standard.md` | **Reviewer:** `egm-design` | **Result:** changes required — 3 Blockers, 10 Major, 4 Nits

*All size and memory figures below are the reviewer's estimates, not measurements; P0/P2 must confirm them.*

## Blockers

### B1. Preview mesh is not the export mesh, so parity (R17/T07) cannot be met
* **Scope:** §01 evaluator rule; §08 package; T07; §04B collar, region tap and paint; §04A intersect highlight.
* **Discrepancy:** Two different meshes are in play:
  * `evaluateGeometry` runs on `detail.glb`.
  * Babylon GPU-skins the decimated `preview.glb`, which has a different vertex set.

  Vertex comparison across them is impossible. Several live features have no named geometry source: the collar loft, region picking, paint placement and the intersect highlight.
  * If they use the LOD, the screen and the print diverge.
  * If they use the detail mesh, the main thread holds it all on the CPU and the worker loads it again.
* **Recommendation:**
  * Parity compares the preview with the evaluator on the same LOD, plus a separate LOD → detail bounds and landmark check.
  * Store collar and paint against detail-surface coordinates and project them onto the LOD for display.
  * Hand the worker the already-loaded buffers.

### B2. Self-intersection relies on an unbounded whole-body SDF remesh in a single-threaded wasm worker
* **Scope:** §07 posed self-intersection; O-SELF; P1.
* **Discrepancy:** Sit and lie are core poses. A dense grid at print resolution is billions of cells, against wasm32's 4 GB limit (and less in Safari workers). Also missing:
  * an algorithm, a voxel budget and a fallback
  * a plan for fit corners, which move where intersections occur.
* **Failure:** The common export either runs out of memory or is labelled slicer-dependent by default, which contradicts R23.
* **Recommendation:** Before Gate B, take one of these and record it in DECISIONS with the rejected options:
  * pin a sparse, narrow-band, region-restricted algorithm with a hard voxel ceiling, or
  * evaluate the cheaper alternatives the spec doesn't consider:
    * sit and lie as corrective rest shapes per breed, or
    * the body as overlapping closed limb and torso shells, so self-intersection becomes overlap between separate solids, which union (or P0s) already handles.

### B3. The package byte budget vs the fit-heavy morph design vs the 1 GB Pages cap
* **Scope:** §01 retention; §04B fit; §08 package; D-MESH-1; D-RETAIN-1.
* **Discrepancy:** 700 MB ÷ (8 breeds × 3 revisions) ≈ 29 MB per package. The print-detail mesh carries dense morphs for:
  * build, legs and muzzle
  * up to 4 ear and 4 tail shapes
  * the face
  * correctives

  That is about 12 MB per dense morph at ~500k vertices. Sparse export is unverified, and the rest-position map needs float precision.
* **Failure:** Retention collapses to live-only, which breaks reopening. The only remedy is reversing D-MESH-1 after sculpting has started.
* **Recommendation:** Decide before Gate B. The unconsidered candidate is a mid-resolution skinned runtime mesh plus a baked displacement map, applied at export. That keeps one topology, cuts the download about tenfold, and also resolves B1.

## Major

* **M1. Fit is implemented twice.** Goldens use Blender references for fitted states, so Python re-implements `applyFit` and the two drift apart. Use Blender references only for the unfitted rest and pose fixtures. Fitted goldens become TS snapshots guarded by invariants. Add "Babylon accepts recomputed inverse binds" to O-TOOLS.
* **M2. App deploy and asset release are coupled with no compatibility check.** Old tabs can read a newer `breeds.json`, and old lazy chunks 404 after a deploy.
  * Each `breeds.json` entry carries `rigVersion` and the minimum app version, and the loader refuses incompatible packages with "reload to update".
  * Catch chunk-load failures and prompt a reload.
  * Add a `version.json` check.
* **M3. Pages bandwidth is a hard ceiling** (~100 GB/month, tens of MB per breed load).
  * Serve the immutable `breeds/<id>/<rev>/` from an object store or CDN with immutable cache headers; this is still no backend.
  * Keep loaded packages in Cache Storage by `assetRevision`.
  * Record the alternative in DECISIONS. It also removes B3's retention squeeze.
* **M4. "Printable" is calibrated to the owner's setup but shown to every user.** The user never picks a slicer, and P0s ran on the owner's slicer.
  * "Printable" requires the in-browser union and resolve to pass, so it is slicer-independent.
  * Overlapping-shell output is an opt-in for named slicers.
  * The result screen says "calibrated on <printer/resin>".
* **M5. Full-colour transfer has an undefined provenance rule and an unbudgeted cost.** "Same component" is meaningless after union or SDF; nearest-point sampling bleeds at the collar and tag junctions; unwrapping 1–3M triangles in wasm takes minutes and gigabytes. The rejected option rests on a false premise: Manifold *does* carry UVs through Booleans.
  * Keep the original UVs on surviving faces and re-unwrap only new faces onto an extra atlas page.
  * Carry a source-component id as a vertex property.
  * Budget unwrap time and memory in P2/P4.
* **M6. "Never an adjacent limb" is unenforceable with rest-space radius dabs** (ear vs cheek, inner thigh vs belly).
  * Store the picked region or surface id with each dab and gate the dab by that mask, or by geodesic distance.
  * Define the painting-layout revision as a hash of UVs + rest-position map, and add it to the manifest and the revision table.
* **M7. Sculpted coat silhouettes force a breaking change later.** A procedural coat must either double the volume or replace the body topology, which invalidates paint and attachments. D-SCALE-1 measures "body without coat", but these bodies include coat. Choose one now:
  * the coat upgrade ships as a new package id, or
  * sculpt the silhouette as a separate closed coat-shell component from day one.
* **M8. Migration is too short-lived for a keepsake product.** "Current and previous major" strands files kept for years, and "0.x until public release" is unsafe on a site public from Gate 0.
  * Chain per-major migrators.
  * Define "public release" as the first deploy that offers Save.
* **M9. `look-<ver>.json` is a hidden coupling across all breeds.**
  * Adding a region rebuilds every breed: make masks optional per breed, with a fallback region.
  * A new accessory type is a code release, not a package release; say so.
* **M10. Alternatives and Risks are only partly met.**
  * Unrecorded alternatives: Babylon vs three.js, React, client-only vs a local helper, Pages vs an object store, runtime mesh + displacement, limb shells vs SDF.
  * No risk register: authoring throughput, malicious or huge project files, the CJK font payload.
  * Move O-AUTHOR before the O-BREEDS freeze.

## Nits

1. Undoing `switchBreed` re-fetches a disposed package and may fail; keep the previous breed's CPU data until the next switch, and define what a failed undo does.
2. The tail "curl" control adds curl on top of an already-curled rest tail; normalise it relative to the fitted rest.
3. `ExportSnapshot` references the package, so the worker re-fetches it and retention may have dropped it; transfer the verified buffers instead.
4. The CJK font is ~10–20 MB (subset it or load per glyph); the T13 CI matrix needs a runtime budget or a nightly job.
