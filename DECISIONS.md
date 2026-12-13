# mixo-k9: Decisions

What was decided and why, so nobody "fixes" a deliberate choice; and what is still open, with the gate it must be settled by and the default used until then. Contracts live in [TECHNICAL_SPECIFICATION.md](TECHNICAL_SPECIFICATION.md) (cited as §NN), gates in [BUILD-PLAN.md](BUILD-PLAN.md).

## Decided

Each entry: decision, reason, rejected options. "Owner" means the owner decided it; "debate" means settled between two independent reviews (Codex gpt-6-astra and Claude Fable) and adopted at the owner's request; "review" means a finding of the EGM review (`egm-review/`, 2026-12-13) applied in v0.10.

### Product (owner)

| Id | Decision | Why | Rejected |
| --- | --- | --- | --- |
| D-OUTPUT-1 | The product ends at a downloaded file: STL (or the profile's format) that the user prints themselves or takes to a print service. No ordering, no printing on the user's behalf (§01). Owner, 2026-12-13. | Keeps the app static and the scope to design + export. | The owner printing and selling; a print-service integration. |
| D-PLATFORM-1 | Chrome on desktop and Android, and every phone. On iPhone every browser (Chrome included) uses Apple's WebKit engine, so "all phones" means WebKit must pass too (R16). Owner, 2026-12-13. | Owners customise on their phones. | Desktop-first with mobile as a reduced viewer (v0.9); Firefox and desktop Safari as targets. |
| D-UI-1 | Industrial look, kept minimal: light scheme only (the skill's Industrial default); ink edges, key lip, red primary, LED status dots and readouts; no ornament (no registration crosshairs, tick dials or dot-grid hero) (§04A). Owner, 2026-12-13. | Owner's choice of look; "minimal" removes the decorative layer on a small phone screen. | Flat; full Industrial ornament; a dark scheme. |
| D-BLENDER-1 | Blender 5.2.0 LTS (build 2026-07-14, installed on the owner's machine) and its bundled glTF exporter. A newer release is adopted only as its own reviewed change (ASSET-PIPELINE). Owner ("latest Blender"), 2026-12-13. | Latest installed, and an LTS line. | Floating "latest" (an exporter update re-splits vertices and moves every golden). |
| D-SCOPE-2 | **Full launch.** Everything is in the first release: breeds, fit, colour with free painting, collars and tags (Latin and CJK text), pose presets and sliders, Rotate joints and Drag paws, open mouth and tongue, procedural coats, resin, FDM and full colour, STL and 3MF (BUILD-PLAN gates B–I). Owner, 2026-12-13. | Adding bones or features to released breeds later is messy; build them in once. | Thin launch (D-SCOPE-1, v0.10). |
| D-RIG-2 | **Every bone any feature needs is in the rig from the first breed**: spine, limbs, paws, tail chain, ear chains, jaw, tongue chain, eyes and eyelids. `rig-1.0.0.json` is frozen at Gate B entry from the Gate A2 Labrador, and every breed package ships all of it — including mouth interior, teeth and tongue solids — even before the feature that drives it is switched on. After 1.0.0, bones are never added to a released breed except as an optional additive minor (§03). Owner's reason for D-SCOPE-2. | Re-rigging released breeds would change every topology, weight, golden and saved pose. | Adding face and posing bones when those features ship. |
| D-MOD-1 | **Content is modular.** Breeds, breed variants, poses, colours, markings, patterns and collars are each one item in its own files with its own version; indexes are generated; code never names content; items declare what they need; saved projects store values and versioned references; CI tests every item against every breed (§01 Extension points, R24). Owner, 2026-12-13. | Adding a dog, a pose or a colour must never break existing dogs or saved projects. | One shared `look` file listing every preset and collar (v0.9–v0.10; adding one rebuilt the vocabulary for every breed); hand-edited index files. |
| D-PARTS-1 | **Ears and tails are swappable catalogue parts usable on any breed** (erect, drop, rose, button ears; saber, curled, plume, bob tails), attached to the shared ear and tail chains, scaled by chain length, skinned to them, unioned into the export solid; plus a fourth fit slider, Body length (§04B). Owner's Gemini reference, adopted 2026-12-14. | Half of owners have mixed breeds; parts turn ~22 sculpted bodies into hundreds of believable dogs with no extra sculpting. | Ear and tail shapes locked per breed (v0.12); ~5 separate armatures (Gemini's suggestion) — rejected because D-RIG-2's one shared rig makes every pose and part work on every breed. |
| D-PROFILE-1 | Three print profiles: resin, FDM, full-colour Mimaki; each has its own limits, checks and formats (§07). Owner, 2026-12-13. | The brief names all three; one set of limits would be wrong for at least two. | One generic "printable" check. |

### Architecture

| Id | Decision | Why | Rejected |
| --- | --- | --- | --- |
| D-UNIT-1 | Blender Unit Scale 1.0 (metres), millimetre display (ASSET-PIPELINE). | Unit Scale 0.001 risks a 1000× exporter error; with 1.0 there is no conversion anywhere. | Unit Scale 0.001 with conversion. |
| D-EVAL-1 | `evaluateGeometry` (plain TS) is the reference; Babylon may GPU-skin the preview, checked against the evaluator run on the same mesh (§01). Debate; parity wording from review. | One source of truth for export, goldens and print. | Babylon as the evaluator; comparing vertices across two different meshes (v0.9 T07). |
| D-LABEL-1 | **Printable means the exported file is a watertight, manifold solid**: closed, every edge shared by exactly two faces, consistent outward winding, no self-intersections, positive volume, and in the intended number of parts (one unless the user chose separate parts — added v0.12 so a loose tooth or floating tag is never Printable). Nothing else decides the label. Profile minimums (feature thickness, text height, overhangs) are warnings shown beside it with one-tap fixes. Owner, 2026-12-13. Replaces D-UNION-1. | A watertight manifold file is what every slicer and print service needs; it does not depend on which printer the user owns. | Slicer-dependent label (v0.9); failing an export on feature size. |
| D-SELF-1 | Posed self-intersection: prevent → detect → resolve; no "accept" path (§07). How "resolve" works is O-SELF. | Boolean union cannot repair one self-intersecting mesh. | Trusting the slicer. |
| D-REV-1 | `assetRevision` = sha256 of `manifest.json`; the manifest lists payload hashes; approval lives in `breeds.json`; all hashes are computed by one TypeScript tool (§08). Debate; single language from review. | No hash that depends on itself; one implementation of each hash. | Circular package hash; Python and TypeScript both hashing. |
| D-REOPEN-2 | A project always opens on the breed's live revision, with a notice if its saved `assetRevision` differs. This is safe because a new revision under the same breed id must be **compatible** (same topology, superset of controls and regions, landmarks within `REVISION_DRIFT_TOL_M`); any other change is a new breed id and the old id is **retired** but stays deployed for its projects. Live + one previous revision of each id stay deployed for rollback (§08). Review; compatible-revision rule from the Codex–Fable check (v0.12). Replaces D-REOPEN-1, D-RETAIN-1. | The promise was already "same pose, current engine"; old assets bought little fidelity and cost a third of the 1 GB budget. | Opening the saved revision; retaining two previous revisions. |
| D-MIGRATE-1 | Schemas start at 1.0.0 with the first deploy that offers Save; from then on every breaking change ships a migrator, and migrators chain (1→2→3), so no saved file is ever stranded (§03). Review. Replaces the 0.x rule of D-RIG-1. | Project files are keepsakes reprinted years later. | Loading only current and previous major; "0.x, no migrators" on a public site. |
| D-IDS-1 | Stage and mode ids use screen words (§11). Debate. | A person reads a screen word and finds the id without a lookup. | `edit.pose.fk`. |
| D-SCALE-1 | Target dimension is measured on the posed body without coat, collar or base; those come after scale (§07). Debate. | No iteration against coat growth. | Including coat in the target. |
| D-CANCEL-1 | Cancel = terminate the worker and start a fresh one (§08A). Debate. | No half-cancelled state. | A cancel message with acknowledgement. |
| D-COLOURXFER-2 | Full colour keeps the breed UVs on every face that survives geometry processing (Manifold carries UVs and a source-component id as vertex properties through Booleans); only new faces (collar, tag, base, remeshed patches) are unwrapped onto an extra atlas page, sampled from their own source component (§07). Review. Replaces D-COLOURXFER-1, whose premise (UVs cannot ride through Booleans) was wrong. | Most of the surface needs no re-unwrap, so the cost is small enough for a phone. | Re-unwrapping the whole final mesh; vertex colour. |
| D-COATSHAPE-2 | Long and curly launch breeds ship with their coat silhouette sculpted in. A later procedural coat ships as a new package id (`pomeranian-coat`), never as a revision of the sculpted one, so saved projects never change size underneath (§04B). Review refined D-COATSHAPE-1. | A procedural coat replaces the body topology; as a revision it would invalidate paint, attachments and saved sizes. | Upgrading in place. |
| D-TOKENS-1 | Contrast is guarded by hash-matching copied tokens, plus contrast checks only on k9's own palette roles (§04A). Debate. | The skill owns token contrast. | Re-measuring every token. |
| D-DOCS-1 | Four documents (spec, build plan, decisions, asset pipeline), START-HERE at Gate 0, handoff in project memory. Debate. | Smallest split that separates contracts, order and reasons. | ADR folder; repo handoff file. |

### Stack (review: the alternatives were never recorded)

| Id | Decision | Why | Rejected |
| --- | --- | --- | --- |
| D-STACK-1 | Babylon.js for rendering. | First-party glTF loader with skins and morphs, gizmos and picking; WebGL2 everywhere including iPhone WebKit. | three.js (equal capability; more glue for gizmos and picking); raw WebGL. |
| D-STACK-2 | React for panels only; the viewport and engine live outside React's render loop. | Panels, forms and three-language text are React's strength; the scene is not. | Plain DOM (more hand-written state wiring); Svelte (no team reason). |
| D-STACK-3 | Vite, static build, GitHub Pages. | Static hosting matches D-OUTPUT-1; no server to run. | A backend or serverless functions; another static host (see O-HOST). |
| D-STACK-4 | Manifold (`manifold-3d` wasm) for Booleans and, first, for the SDF resolve (`levelSet`). | Guaranteed-manifold output, carries vertex properties, one library for both jobs. | CGAL in wasm (size, licence); a bespoke Rust mesher. |
| D-STACK-5 | Single-threaded wasm in Web Workers. | Pages cannot send the cross-origin-isolation headers that threads need. | wasm threads. |
| D-BLEND-1 | **One `.blend` for all dogs, one collection per breed; the K9 panel is a single pasted script, not an installed add-on** (re-run reloads it, a Blender restart removes it). ASSET-PIPELINE "Asset iteration workflow". Owner, 2026-12-14. | Nothing to install; never leaks into other Blender projects; all dogs in one place. | One `.blend` per breed; an installed add-on or extension. |
| D-CI-1 | **No GitHub Actions.** Every check runs on the owner's machine; `npm run deploy` runs build, test, guard and walk, then pushes `dist/` to the `gh-pages` branch that Pages serves. Wherever these docs say "CI", read "the local check run" (`npm run deploy`, or the START-HERE pre-push list). The repo is public (owner, 2026-12-14). Owner, 2026-12-14. | Actions minutes run out. | A Pages-from-Actions workflow (built in Gate 0, removed the same day). |
| D-STACK-6 | glTF-Transform for reading and writing GLB in Node and the worker; gltfpack (meshoptimizer) for the preview LOD and compression. Both unverified for skinned, morphed meshes until Gate A. | Existing tools replace a custom decimate-and-transfer step and keep LOD vertices a subset of the detail mesh. | Custom LOD morph transfer in Blender (v0.9). |

## Recommended, awaiting the owner

These change what users see, so they become Decided only when the owner accepts them. The plan uses them as defaults until then.

| Id | Recommendation | Why | Rejected |
| --- | --- | --- | --- |
| D-FIT-1 | Mixed breeds start from the nearest launch breed (list filtered by size, ears, coat length), then fit: build, legs, muzzle, ear and tail shapes, and Shoulder height as a uniform scale under More (§04B). | Fit on one topology keeps regions, collar and coat attached. | Separate mixed-breed models; a wizard; swappable body parts. |
| D-COLOUR-1 | Colour layers: base colour + lighter belly → markings preset → region colours ("tap an area") → paint → fixed features; paint dabs are masked by the region they were painted on (§04B). | One tap gives a correct dog; region taps cover white chests and socks without brush skill; region-masked paint cannot bleed onto a nearby part. | Unmasked rest-space dabs (bleed between nearby parts). |
| D-ACC-1 | Collars at launch: none, flat, rolled; tag fused to collar and chest; too-small text is warned with one-tap fixes, never dropped (§04B). | Prints connected on every breed and pose. | Chain and bandana at launch; dropping text silently. |
| D-PRINTSEL-1 | Print profile shown in the footer from the start, never a forced question; Export asks only if unset (§04A). | Users learn early what their printer can do. | First-run questionnaire. |

## Open

Each entry: what must be decided, the gate it blocks, and the default until then.

| Id | Decide | Due | Default until decided |
| --- | --- | --- | --- |
| O-MESH | What ships per breed: (a) the full detail mesh with every fit and shape morph (meshopt-compressed), or (b) a mid-resolution skinned mesh plus a baked displacement map applied by the worker at export. Decided from the real Labrador package measured at Gate A2 against the per-breed byte budget and phone memory. | End of Gate A2 | (b): it is the only option likely to fit phones and 1 GB. |
| O-SELF | How sit and lie are made one solid: (a) corrective rest shapes per breed, (b) Manifold `levelSet` narrow-band remesh of the intersecting regions with a hard voxel ceiling, (c) overlapping closed limb and torso shells unioned. Decided from Blender trials on the Labrador at Gate A2 and a phone memory test. | End of Gate A2 | (a) where it works, (b) otherwise. |
| O-HOST | Whether breed packages move from Pages to an object store or CDN with immutable caching. Decided from measured package size × expected loads against the Pages 100 GB/month soft limit, and from storage: every retired breed id keeps one package deployed forever. | Before launch | Pages, with Cache Storage keeping loaded packages on the device. |
| O-ENV | Fill the BUILD-PLAN environment rows marked for each gate. | Per row | None: blocks that gate. |
| O-TOOLS | Verify each claim marked unverified, at the gate that uses it (BUILD-PLAN lists them per gate). | Per gate | Designs as written. |
| O-RIG | The full canine bone map (D-RIG-2), anatomical frame and limits. First try Rigify's quadruped metarig and Auto-Rig Pro's dog preset at Gate A2, adding jaw, tongue and eye bones; a canine rigging review if either misses a feature's needs. | End of Gate A2 (frozen as 1.0.0 at Gate B entry) | Rigify quadruped naming plus face chains. |
| O-AUTHOR | Hours per breed (sculpt, rig, weights, fit morphs, masks, UVs), measured on the Labrador at Gate A2, plus the rig-fitting hours on the Pug and Dachshund blockouts (A2 step 3b). | End of Gate A2 | None: blocks the O-BREEDS freeze. |
| O-BREEDS | **Proposed (2026-12-14, owner's Gemini reference + main session): about 22 base breeds**, one per silhouette: Labrador, Golden Retriever, German Shepherd, French Bulldog, Pug, Dachshund, Chihuahua, Toy Poodle, Pomeranian, Shih Tzu, Beagle, Corgi, Border Collie / Australian Shepherd, Cocker Spaniel, Boxer, Great Dane, Yorkshire Terrier, Miniature Schnauzer, Shiba Inu, Bernese Mountain Dog, Maltese, Greyhound / Whippet. Ranked against registry data in `research/breed-popularity.md` (2026-12-14): Maltese replaces Boston Terrier (Japan ~6%, Taiwan top 3; French Bulldog with parts covers Boston), Cocker Spaniel replaces Cavalier (UK's #2; Cavalier is a smaller, shorter-muzzled Cocker by sliders). Kept Great Dane and Bernese for the giant silhouettes; Rottweiler is Boxer + build + muzzle. Estimated pedigree coverage: Japan 82–90%, US 70–75%, UK 55–65%, Taiwan ~75% (estimates; Taiwan and UK sources incomplete). Set the launch count from O-AUTHOR's hours per breed. | After Gate A2 | These eight. |
| O-OBJECT | Base (none, flattened paw contacts, optional plinth), stability warning, hollowing. | Gate B | Flattened paw contacts, stability warning only, no hollowing. |
| O-SIZE | The qualified default print size per profile (the size every default dog must export printable at). An output of Gate B prints, recorded here. | Gate B | 80 mm shoulder height. |
| O-FDM | FDM feature, relief and text minimums; base always added or offered. | Gate B | 0.8 mm features, 0.4 mm relief, base always on (starting guesses). |
| O-MIMAKI | Which textured bundle the Mimaki preparation software takes (Mimaki lists OBJ, VRML and 3MF — verified from its 3DUJ-553 specification), whether it unions overlapping textured shells itself, and the usable DPI. Probed at Gate A (P0c), settled at P4. | Gate D | OBJ + MTL + PNG atlas. |
| O-COAT | Procedural coat method per category. | Gate H | Short and medium first. |

## History

v0.12 (2026-12-13): Codex review of v0.11, each point checked by Fable — one-piece check in Printable; compatible-revision rule and retired breed ids, so saved projects keep catalogue values exactly and the breed within tolerance; versioned pattern and coat generators kept side by side; data additions vs engine extensions; pose layers versioned and overrides defined; displacement and coat steps placed in the export order; all eight fit corners plus a combined state; phones must complete a download; full rig proved on Pug and Dachshund blockouts before freezing; belly mask at Gate B.

v0.11 (2026-12-13): owner — Printable means watertight manifold, feature minimums become warnings (D-LABEL-1); full launch, not thin (D-SCOPE-2); the full rig, face bones included, frozen from the first breed (D-RIG-2); content modular, one item per file with versions and a catalogue (D-MOD-1, R24).

v0.10 (2026-12-13): owner answers (download-only output, Chrome and every phone, Industrial minimal, Blender 5.2.0 LTS) and the EGM review applied — thin launch recommended; new gate order with a Blender-only print (Gate A2) and an early Mimaki probe (P0c); "Printable" made slicer-independent; projects open on the live revision; chained migrators; colour composition specified and paint moved after launch; colour transfer keeps UVs; stack alternatives recorded; O-MESH, O-SELF, O-HOST, O-SIZE opened; risks section, terms table and toolchain added.

v0.9 (2026-12-13): final Fable–Astra debate — colour atlas after geometry processing; rest-space patterns; fit as rest anatomy with recomputed inverse binds; eight archetype breeds with sculpted coat silhouettes; region colours; collars none/flat/rolled; print method visible from the start; `look-<ver>.json`.

v0.8 (2026-12-13): owner's product brief — print profiles, breed coverage and fit, colouring, collars, fool-proof flow.

v0.7 (2026-12-13): split into four documents; R13–R18, editor UI contract, runtime contracts, code organisation, reopening rules, manifest-hash `assetRevision`, export order, Gate 0, environment table.

v0.6: asset iteration workflow; computed revisions; coat attachments against the exported GLB; pinned Blender; two-repo storage; goldens.

v0.5: one skinned print-detail mesh; Unit Scale 1.0; posed self-intersection strategy; one requirements table; non-goals.
