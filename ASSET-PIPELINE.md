# mixo-k9: Asset pipeline

How breeds are authored in Blender and how a change reaches the live site. This file moves to the asset repo when that repo exists. The browser-side contracts it must satisfy (breed package, revisions, reopening rules) are in [TECHNICAL_SPECIFICATION.md](TECHNICAL_SPECIFICATION.md) §08; the gates that first prove this pipeline are in [BUILD-PLAN.md](BUILD-PLAN.md).

## Blender asset production

### Human input contract

Supply a neutral standing sculpt with clear limb separation, consistent orientation and real-life anatomy. Author at actual size in Blender Metric, Unit Scale 1.0 (1 BU = 1 m), Length unit Millimeters, so the artist reads millimetres while the file stores metres. Mark pelvis, spine, shoulders, elbows, wrists, hips, stifles, hocks, paws, jaw hinge, ear roots and tail root/tip. For open-mouth posing, model or approve mouth interior, teeth, gums and tongue. Specify coat regions, growth direction and reference appearance. Identify each intended print solid and whether it is closed and consistently oriented; record any intentionally separate parts.

### Mesh roles and topology revisions

Two versioned topologies, not four:

- **Source sculpt** — the creator's original. Never modified; never shipped to the browser.
- **Detail mesh** — the high-resolution, closed print surface derived from the sculpt. It is skinned directly to the breed skeleton (weights transferred in Blender from the cage, then cleaned), carries the morph targets, and ships as its own skinned GLB. Coat roots attach to this mesh as exported (spec §06). Its `topologyRevision` is computed from the exported GLB (spec §08), never typed.

The **deformation cage** is an authoring aid only: a clean low-poly mesh used to paint and inspect weights before transfer. No runtime cage-to-detail binding exists, because glTF has no portable way to express one and a browser implementation would be a large unscoped job. Trap: if weight transfer to the detail mesh produces artifacts, fix them in Blender on the detail mesh; do not reintroduce a runtime binding.

The **preview LOD** (optional) is a build output, never hand-edited. Trap: Blender will not apply a Decimate modifier to a mesh that has shape keys (unverified), so the build decimates a basis-only copy of the detail mesh, then transfers weights and each morph target from the detail mesh by closest-surface projection. Coat roots are stored as surface positions on the detail mesh and re-projected onto the preview mesh at build time; the preview coat is labelled approximate, and export always evaluates the detail mesh. P0 verifies the transferred morphs against the detail mesh within a fixture-defined tolerance.

### What every breed package must carry for customisation

The editor's fit, colour and collar steps (spec §04B) work on every breed only if every breed ships the same pieces:

- **Fit controls** (build, leg length, muzzle length; ids in `schemas/look-<ver>.json`), each authored as a morph target on the detail mesh **and** the fitted rest-joint positions that match it. The browser recomputes inverse bind matrices from those joints (spec §04B); the validator checks each fitted joint against its landmark on the morphed mesh at both extremes and at the mixed corners. Size is a uniform scale and needs no authoring.
- **Ear and tail shapes** the breed supports, authored as rest shapes (morph plus fitted rest joints) on the same mesh, never separate meshes that would need joining. A bob tail is an authored stub; the validator rejects degenerate or too-thin geometry under every shape.
- **Region masks** for every region id in `look-<ver>.json` (muzzle, mask, eyebrows, ears, chest, belly, back/saddle, legs, paws, tail, tail tip; left and right where the region has sides), soft 8-bit, painted on the breed's UVs; composition order is fixed by spec §04B.
- **Rest-position map:** the unfitted rest position of the surface at every texel, so patterns and paint are evaluated in rest space and cross seams.
- **Fixed-features texture:** eyes, nose, pads, claws, mouth and teeth.
- **UVs** laid out for print-resolution colour: no overlapping islands, seams on the underside where possible.
- **Standard coat colours** for the breed, and whether it has a lighter belly by default.
- **Coat silhouette** sculpted into the detail mesh for long and curly breeds, so the breed ships before the procedural coat gates.

The validator rejects a package missing any of these, so a new breed cannot ship half-customisable.

### AI-assisted authoring stages

- Import and normalize transforms without changing physical size; retain original sculpt. Retopologize or create a deformation cage; preserve silhouette and joint loops. Transfer cage weights to the detail mesh and clean them. Automated remeshing is not guaranteed to produce animation-quality topology.

- Fit a canonical deformation rig to landmarks; preserve semantic names, hierarchy and axis conventions. Set rest matrices and breed-specific limits. Generate weights, normalize influences and inspect joint deformation.

- Create UVs, bake color and PBR maps; use licensed references or procedural textures. Separate color, normal and true height maps. Avoid treating image texture as printable detail.

- Generate coat geometry from masks and guide curves; transfer weights or store root attachments. Generate attachment data against the exported detail GLB, not the Blender mesh, and version it against that GLB's computed `topologyRevision`; regenerate it after any detail-mesh change. Create preview and export detail variants. Bake unsupported modifiers or implement their equivalent at runtime. Verify that the chosen GLB export profile preserves both skinning and morph targets.

- Test standing, sitting, lying, raised paw, mouth opening and tail extremes. Export GLB plus manifest, report and editable BLEND. Blender IK is optional for authoring QA; constraints/drivers are not portable GLB runtime logic.

### Automation boundary

An AI coding agent can write and run scripts only with actual Blender execution access. Prefer a deterministic add-on or headless batch CLI over per-breed improvisation. Human approval is mandatory for anatomy, weight artifacts, fur flow and texture quality. Plan explicit artist repair time for topology, weights, mouth interiors and grooming; automation success does not remove that work. Record seeds, inputs, topology revisions and validation results. Never overwrite source sculpts.

**Pinned tools.** The Blender version and glTF exporter version are pinned in the asset repo; the validator rejects a build from any other version. Trap: an exporter update can reorder or re-split vertices, which changes every `topologyRevision`, every coat attachment and every golden fixture at once. Upgrading Blender is its own reviewed change that rebuilds all breeds and re-blesses goldens (spec §09).

**Hand repairs are protected.** Each pipeline stage (cage, weights, UVs, textures, grooming, correctives) records its output in the build report as `generated` or `hand-edited`. A script refuses to regenerate a hand-edited stage unless run with an explicit overwrite flag, and even then first saves a numbered copy of the `.blend`. `.blend` files cannot be merged, so one writer (a person or a script run) edits a given breed file at a time; the asset repo locks it (Git LFS file locking, unverified) while it is checked out for editing.

**Approval is recorded outside the package.** Approval is the release commit that points `breeds.json` at a revision, with `approvedBy` and `approvedOn` beside the pointer (spec §08). Trap: never write approval into the manifest; that changes `assetRevision`, which is the hash of the manifest, so the approved bytes would no longer exist.

## Asset iteration workflow

The same loop serves a weight fix, a mesh edit, a new morph and a new breed. Target: under one minute from saving a `.blend` to seeing the change in the local browser.

1. **Edit** the breed `.blend` in the asset repo (never the source sculpt). Take the file lock first.
2. **Build:** `k9 build <breed>` runs the pinned Blender headless (`blender -b <file> --python build.py`, unverified invocation) with the recorded export profile. It writes `detail.glb`, the preview LOD, coat attachments, the manifest and a build report into `out/<breed>/<rev12>/` (the first 12 hex characters of `assetRevision`), writing every payload file's sha256 into the manifest and then hashing the manifest (spec §08) and regenerating coat attachments when topology changed.
3. **Validate** (part of build): rejects wrong Unit Scale, wrong Blender version, unnormalized weights, open intended solids, missing semantic bones, morphs or controls, rest bounds outside the manifest, and a GLB over the breed's byte budget (set by BUILD-PLAN P0).
4. **Preview:** the local dev server watches `out/` through `K9_PACKAGE_ROOT` and reloads the breed in place, keeping the current pose, camera and coat settings, and showing what changed. A package that fails to load leaves the last good one on screen with the error.
5. **Check:** `k9 check <breed>` runs that breed's golden fixtures (spec §09). A change to the shared rig, a schema, the solver, the evaluator or the pinned Blender runs `k9 check --all`. Drift fails; updating a golden is an explicit, reviewed re-bless.
6. **Approve:** the creator reviews anatomy, weights, fur flow and texture in the browser.
7. **Release:** `k9 release <breed>` copies the package to `breeds/<id>/<rev12>/` in the site repo (one commit), then points `breeds.json` at it with `approvedBy` and `approvedOn` (a second commit; this is the approval record). CI re-hashes the package, re-runs schema, golden and deployment checks, and enforces the `breeds/` size budget.
8. **Live:** the app fetches `breeds.json` uncached and then immutable package files.
9. **Rollback:** revert the `breeds.json` commit. The previous two revisions of every breed stay deployed (within the size budget) so rollback never needs a rebuild. Saved projects reopen under the spec §08 reopening rules.
10. **New breed:** the same steps, plus its own landmarks, goldens for every P1 pose and a P3 pose-portability run before it is listed in `breeds.json`.
