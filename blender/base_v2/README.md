# blender/base_v2/

Base mesh v2: the one modular dog every breed is fitted from (`research/base-mesh-v2-plan.md`; DECISIONS
D-BASE-2, D-SOCKET-1). It replaces the Labrador-derived master (`placeholder/make_labrador_cage.py`,
D-MODEL-1) at the pipeline switch (plan step 4); until then the old master is untouched and still builds the
shipped dogs.

| File | What it is |
| --- | --- |
| `spec.json` | The fixed numbers: socket rings, the quad budget, the morph budget, the skeleton minimums. Read by the two scripts and by `tests/guards/base-v2.mjs`. |
| `face_v2.py` | **The face, numpy only** (step 1b): eye holes and lid rings, eyeballs, mouth and cavity, nose pad, tongue, the flews key and the expression keys. `cage_v2.build_cage` calls it; its Traps say why the lids are planes through the corner line. |
| `face_rig_v2.py` | **The face in Blender** (1b): weights by tag (over bone heat), the blink turn, and the face gates (blink, eye turn, mouth open). |
| `cage_v2.py` | **The mesh, numpy only.** `build_cage()` returns vertices, quads, pieces, vertex groups and sockets; also the socket and budget rules and the muzzle shape. `python blender/base_v2/cage_v2.py` is its selftest (closed, all quads, outward, exactly symmetric, sockets, budget, each rule shown failing once). |
| `make_base_v2.py` | **Blender side.** Builds the base into a mm scene with the K9 rig, fits the cage so its Subdivision meets the designed shape, adds the 32 fit keys and 6 expression keys, skins by tag, measures (face gates too) (crossings at rest and every key end, symmetry, sockets, budget) and writes `base_v2.summary.json`. `B --python blender/base_v2/make_base_v2.py -- [--out DIR] [--renders]` (B = Blender 5.2 `-b --factory-startup`). The .blend goes to `.tmp/dogbuild/v2/base_v2.blend` (a build product, not committed). |
| `parts_v2.py` | **The ear and tail parts on the sockets, numpy only** (step 2): `build_part` cuts a catalogue part (`blender/parts/part_shapes.py`'s shapes) into rings joined to its socket ring by slot; an ear steps down from 12 to 8 inside the part. `PART_FIT` says where each part's path starts, `HUG` which of a hanging or folded ear's rings lie on the head. `python blender/base_v2/parts_v2.py` is its selftest. |
| `make_parts_v2.py` | **The parts in Blender** (step 2): merges each part on a copy of the fitted base (both ears for an ear part), lays its chain along it, skins it, checks it (quads, closed, symmetry, crossings at rest and posed) and writes `parts_v2.summary.json`; `--renders` for the sheet, `--tune` to search `PART_FIT` and `HUG`. Needs `.tmp/dogbuild/v2/base_v2.blend`. |
| `export_parts_v2.py` | **The parts as catalogue items, in a TEST catalogue** (`.tmp/dogbuild/v2/catalogue`, read with `K9_CATALOGUE_ROOT`): each part cut off its merged base with one open root ring, in metres, skinned to its chain only, its root joint on the anchor the app computes. Needs `parts_v2.blend` and the live base-v2 package. Never writes catalogue/. |
| `seat_v2.py` | Pure: a packaged GLB read the way the app reads it (interleaved buffers), the socket rim the app cuts, the root anchor and chain length `fitPart.ts` uses. `python blender/base_v2/seat_v2.py` is its selftest. |
| `parts_v2.summary.json` | What the last parts build measured (generated). |
| `review_sheet.py` | The owner's sheet from the renders and the summary: `python blender/base_v2/review_sheet.py --step 1b` writes `.tmp/dogbuild/v2-step1b_{1,2,3}.jpg` (page 3, the face, only from 1b); `--step 2` writes one page per part, `.tmp/dogbuild/v2-step2_<part>.jpg`. |
| `base_v2.summary.json` | What the last build measured, and the geometry the guard re-checks (socket rings, bone ends). Generated; never edit it. |

## Step 1a: what is built

A trunk tube of 24-vertex rings (31 stations, rump to nose) closed by a 6x6 grid at each end; four legs out
of 4x2-face holes, with paws and four toes; ONE head on the same tube with a stand-in face (no eyes, mouth or
nose pad: step 1b cuts those in). 1,400 quads, 1,402 vertices, mm, true size (a 0.57 m Labrador), nose to -Y.

The head carries the rows only some breeds use; a lean breed leaves them flat. Each is a vertex group so a
later step can find it without vertex numbers:
- `loops.flews`: two rows just above the lip line along the muzzle (5 and 12 mm above it), for flews and jowls;
- `loops.nose-roll`: two stations close together just ahead of the stop, for the Pug / Bulldog fold;
- `loops.dewlap`: two extra stations in the throat, for the dewlap.

Step 1a's sheet notes, fixed in 1b: the rump is domed back over the pelvis into the tail socket (`RUMP_DOME`,
a rounder end ring, `TUNE`); the shoulder and hip faces are relaxed toward even size (`relax_flanks`); the
upper neck is thickened into the skull base (`NECK_FILL`).

## Step 1b: the face

1,720 quads, 1,728 vertices. Cut into the one head (`face_v2.py`, `face_rig_v2.py`; DECISIONS D-FACE-1):
- **Eyes.** A 2x3-face hole per eye, four ten-slot lid rings (outer, supporting loop, margin, inner lid), a
  socket wall behind the ball and a 3x2 back cap; a 24-quad eyeball shell in it (`eyeball.iris.*` for paint).
  Each lid's rings lie in a plane through the eye's corner line, and both lid bones pivot on that line,
  7.7 mm ahead of the ball's centre: a blink turns each lid rigidly until the margins meet (gap 0.023 mm,
  no crossings), and an eye turned 20 deg never meets a lid. The inner lid is tucked 4 deg past the margin.
  Quality pass (2026-12-15): the opening is a wider almond (58 x 34 deg on the ball, was 50 x 30), the cornea
  sits level with the skin (`EYE_PROUD` 0, was 1 mm: the lids stood up as a button), the outer lid ring is
  thicker, the socket wall stands 3.5 mm off the ball (2.5 put the subdivided inner-lid corners 0.3 mm off a
  turned ball), and `cage_v2.brow()` pushes a brow ridge out over each eye.
- **Mouth.** The band under the lip is opened from mouth corner to mouth corner; the lower lip sits 4 mm inside
  and 4 mm under the upper; three cavity rings and a back strip close it. The jaw takes the vertices joined
  to the lower lip without crossing the upper (`jaw_side`), weighted by ONE field for lip and skin alike
  (`face_rig_v2.jaw_reach`: the distance ahead of a line from the mouth corner down and back to the hinge,
  eased over 20 mm), so the corner stretches instead of shearing; the mandible's underside is a U
  (`cage_v2.JAW_U`, `JAW_DEPTH` deepest just ahead of the corners) instead of a flat slab.
- **Nose pad** with two nostrils on the nose grid; a **tongue** shell of five 8-vertex rings on tongue.01-.04,
  4 mm under the lip line (`TONGUE_DROP`), its weights blended between neighbouring bones so the app's
  `fitJoints` finds shared skin and moves its joints with the muzzle key (rigid weights left the tongue's
  bones behind and the tip came out through the chin of a short muzzle).
- **Muzzle length** (`cage_v2.muzzle_shape`): the long end stretches the muzzle ahead of the stop; the short end
  pulls it in on an exponential (slope 1 at the stop, so no crease), broadens and pads it (Frenchie-style
  jowls), domes the front round the nose and lifts the nose roll. The short key is fitted on its own
  (`fit_surface(target=...)`); the long one stays the moved basis (fitted on its own it crossed: 84).
- **Keys:** `fit.flews.min/.max` (tucked / hanging flews and jowls, 0 at the mouth corner) and six expression
  keys `expr.*` (brow raise, worried, snarl, smile, cheek puff, nostril flare), head only.
- **Weights by tag** over bone heat, then mirrored and cut to 4 influences without splitting a .L/.R tie.

Gates (all on the sheet's page 1, numbers from the summary): blink gap <= 0.1 mm with 0 crossings; eye +-20
deg 0 hits; mouth open 25 deg with the tongue out at rest, muzzle min, muzzle max and full flews, 0 crossings,
shells closed, and no tongue vertex outside the skin (`tongueOutsideSkin`, 0 in all four); expression keys
head-only. Close-ups for the eye are rendered by `compare_shots.py` (fixed cameras on the face and parts, for
before/after sheets).

Quality round 2 (2026-12-15):
- **Short muzzle length.** `SHORT_MAP` is now m x ahead + (1 - m) tau (1 - exp(-ahead / tau)), m 0.3, tau 20:
  slope 1 at the stop as before, 0.3 at the nose (was 0.115, which packed the front 30 mm of muzzle, lips and
  the cavity's front rings, into 4 mm). 125 mm of Labrador muzzle become 51 (was 48).
- **The mouth cavity moves with its lip.** `cage["carry"]` names the lip vertex of each cavity vertex
  (`face_v2.add_mouth`); the short key pulls a cavity vertex back by `CARRY` 0.3 of its lip's pull-back plus the
  rest by its own place, so the short mouth keeps more depth (1 took its back out through the cheeks: 886
  crossings; 0.5: 572).
- **A throat, not a V.** The palate's two back cavity rings take 0.2 and 0.45 of the jaw weight of the floor
  under them (`face_rig_v2.THROAT`), so the open mouth's palate bends down into the floor at the back.
- **Shoulder and hip faces** (debt item 6): `relax_flanks` moves each vertex along the surface only (the
  normal part of the move is dropped; a plain average pulled the flank into the curve, which is why it stopped
  at 3 rounds), 12 rounds over 3 stations each side of a leg's rim (`FLANK_RELAX`, `FLANK_REACH`).
- **Coat material** (`make_base_v2.add_coat`): a `Col` colour attribute (the placeholder Labrador's coat colour,
  dark on the eyeballs and the nose pad) and one matte material reading it, so the export writes COLOR_0 and a
  non-metallic material as every shipped breed has (see Step 3).

Round 2's before/after sheet: `python blender/base_v2/review_sheet.py --step quality2 --before <dir> --after <dir>`,
each dir holding `shots/` (compare_shots.py) and `wire/` (the same with `--wire`, which now also shoots the trunk
side and 3/4 for the shoulder and hip faces): `.tmp/dogbuild/v2-quality2_compare.jpg`.

Known (round 2): the short muzzle's open mouth is better at the lips but still meets in a soft fold at its
back, visible on the 3/4 view; the next cut is a deeper cavity for the short key only (its own cavity key, or
cavity rings that the short key spreads back toward the throat). The soft step where the cheek meets the short
muzzle is unchanged: a wider `SHORT_BROAD` near the stop (0.12, tried) still framed the muzzle in a ring from
the front, because the eye's ring (`eye` ramp, 12-20 mm) stays narrow; the next cut moves that ring with the
muzzle.

## Step 2: the ear and tail parts

Five ears (erect, drop, rose, button, pendant) and five tails (otter, saber, curled, plume, bob), the catalogue's
shapes rebuilt on the sockets (`parts_v2.py`, `make_parts_v2.py`):
- An ear: the 12-vertex socket ring, a step-down band to 8 (each long side's 4 edges meet 2 through one extra
  vertex, 4 quads; each short side 2 quads), six 8-vertex rings along the part's path, a 2 x 2 tip cap: 56 quads.
- A tail: the 8-vertex socket ring, ten 8-vertex rings, a 2 x 2 tip cap: 84 quads.
- Each part's chain (ear.01-03, tail.01-05) is laid along its path in equal lengths on its own copy of the rig;
  the first ring stays with the head (pelvis) and hands over to the chain over the first 15 % (tail 30 %).
- Checked on the subdivided dog at rest and posed (ears out, forward and back 25 deg at the root; the tail up
  40, wagging 35, down 30 spread over its five bones): crossings inside the part fail; crossings against the
  body are the allowed overlap (D-EAR-1) and are only reported.
- `tail-curled` is asymmetric on purpose (`ASYMMETRIC`: the curl leans left).

Quality pass (2026-12-15): an ear's root now hands over to its chain over 0.6 of its length (was 0.15), which
lets the hanging ears come in (its `tuck` and the 22-28 mm stand-off are replaced by round 2's `HUG`, below).

Quality round 2 (2026-12-15), the ears lie on the head (owner: the drop and pendant ears hung wide of the head
"like headphones"):
- **The cause was the test pose, not the ear.** The old "forward" pose turned the ear 25 deg about its bone's Z,
  which the K9 roll rule points forward: that swings a hanging ear INTO the skull (rendered). A flap lying on
  the cheek could only pass it by standing 22-28 mm off. The ear poses are now out (Z +25), forward (X +25) and
  back (X -25); an ear cannot swing into its own head.
- **HUG** (`parts_v2.HUG`, first key hugged, gap mm): from that catalogue key on, each ring of the flap is moved
  onto the base's subdivided rest skin (`make_parts_v2.skin_of`, nearest vertex and its normal), its inner face
  `gap` mm off it (< 0 sinks it in, the allowed overlap) and facing it. The root and the fold keep the
  catalogue path. Drop: start 30 mm down the socket and 12 mm out, hugged from the 4th key at 0 mm; pendant:
  15 down, 12 out, 4th key, -1 mm; rose and button: the folded tip (from key 6) hugged 1 mm off. Without `skin`
  (the selftest, or a caller that does not pass it) the part keeps the catalogue path.
- `--tune` searches lift x out x (first key, gap); every part passes with 0 crossings inside at rest and in all
  three poses. Erect and the tails are unchanged.
- Trap: the hug is measured on the BASE's rest head. The app keeps the part's shape on a fitted breed, so on a
  narrower head the flap stands off by the difference (a breed fit, plan step 4, lays the part on its own head).

Known: the fold of a drop ear still stands ~25 mm out at the top in the front view (12 mm out at the root and
the fold's own rise); nearer (out 8-10) the root band folds in the back pose. The next cut is a socket whose
long side runs front to back for hanging ears (D-SOCKET-1 change, owner) so the flap needs no twist at the root.
`tail-saber`'s 1 crossing pair at the 35 deg wag is gone (0 inside in every pose), but not by a change
to the tail: it went when the base under its root changed (the face pass and step 3's `bare_part_chains`),
so it is a near miss that can come back; the next cut, if it does, is a wider first band at the root's side.
The plume stays one blade: it already uses its whole 84-quad row (ten 8-vertex rings and the cap), so locks
need either a budget row change (owner) or fewer rings, which the 300 deg curl shares. The hanging ears still
stand a little off the cheek at the root (rest: 0 contacts with the body).

## Step 3 (in progress): the base through the app's chain

Done headless, 2026-12-15 (sheet `.tmp/dogbuild/v2-step3_1.jpg`): the base exports through the K9 panel
(`k9_panel.export_dogs` on `base_v2.blend`'s `BaseV2` collection: 0 problems, `detail.glb` 5.95 MB, 38 shape
keys), packages with `npm run package:breed -- <export>/basev2 --id base-v2 --root .tmp/dogbuild/v2/breeds`
(55,040 triangles, preview 13,760), and `tests/unit/breed-evaluation.test.ts` pointed at that root passes
reading, rest, fit, Printable export (R23), own-part regions and nine of ten patterns.

Then (2026-12-15, D-PARTS-3): `make_base_v2.add_regions` tags each socket patch, ring included, at 1 as
`region.ear-own.L/.R` and `region.tail-own` (what a part replaces; the export's subdivision leaves 153 / 81 vertices at
1 and a 48 / 32-vertex rim) and draws `region.mark.blaze` by the old master's rule; `bare_part_chains` hands the
skin bone heat gave the ear and tail chains to `head` and `pelvis`, so the app tells a socket base by its chains
holding none. Re-exported (6.39 MB) and packaged to `.tmp/dogbuild/v2/breeds`: the breed evaluation
(`K9_BREEDS_ROOT=.tmp/dogbuild/v2/breeds`) passes all 43 rows; the pose rows count the eyeballs and tongue by
`src/engine/export/allowedShells.ts`. The app side of D-PARTS-3 is in `src/engine/parts/` (README there).
Not done then: the v2 parts were not exported to the catalogue (done in round 2, below); the phone run. base-v2 is
NOT in `breeds/`: that folder is the shipped catalogue.

The v2 parts in the app (round 2, 2026-12-15): `export_parts_v2.py` writes the ten parts to a test catalogue,
`.tmp/dogbuild/v2/catalogue` (a copy of catalogue/ whose ears and tails are v2's), and the dev server and the tests
read it with `K9_CATALOGUE_ROOT` (launch config `k9-v2-dev`). Each part has one open root ring, 48 vertices on an
ear and 32 on the tail once subdivided: the count of the body's socket rim, so the app seats it (D-PARTS-3). On the
base-v2 package all ten parts export Printable standing at the phone budget, and an ear and tail swapped with
every fit slider at either end (`K9_SLOW_BREEDS=.tmp/dogbuild/v2/breeds K9_CATALOGUE_ROOT=.tmp/dogbuild/v2/catalogue
npm run test:slow -- tests/slow/parts-export.slow.ts`, 12 rows); the breed evaluation passes its 43 rows with
both roots set. The drop ear and saber tail seen seated in the viewport: `.tmp/dogbuild/v2-parts_app.jpg`.
Known: fitPart moves a part's root joint onto the socket's anchor and scales the part by chain length (breed /
part), a v1 rule. The export puts the root joint on that anchor and draws the joints toward it until the chain is
the base's length, so on base v2 a part lands unmoved and unscaled, but its bends move (up to 39 mm on the erect
ear, 87-138 mm on the tails): posed in the app, a part bends in the wrong places. The open ring also lands 4.6 mm
(ear) / 5.4 mm (tail) from the body's rim (an open boundary subdivides differently) and seatRing pulls it the rest.
The next cut is a seat rule in `fitPart.ts`: a part that seats is authored in the base's space and is neither moved
nor scaled, so its own joints can ship as they are. Parts are drawn white in the viewport (paint per piece is not
built, D-PARTS-3).

The base's material (round 2): an export with no material falls back to glTF's default material, metallic 1,
and the dog rendered dark grey in the app. `add_coat` now gives the base what every shipped breed's GLB has:
COLOR_0 (linear VEC3, from the `Col` attribute, coat and dark eyes and nose) plus one matte, non-metallic,
double-sided material; packaged as 95afbeaceb19 it shows matte and coloured in the viewport. The scratch package
that "went invisible" (5de45e564cbb, a material and no COLOR_0) was put live again and drew normally, grey, with its
parts: the invisibility did not come back and its cause is not known (the GLB is not it). Package with
`--title "Base v2 (draft)"`, or the breed list shows the id.

## Sockets (D-SOCKET-1)

| Socket | Ring | Patch | Start vertex | Winding |
| --- | --- | --- | --- | --- |
| `ear.L` | 12 | 4 faces down the skull side x 2 along it, stations 18-20, ring lines 2-6 | the front-top corner; then down the front edge | counter-clockwise seen from outside |
| `ear.R` | 12 | the mirror | vertex i is the mirror of `ear.L`'s vertex i | (so clockwise from outside: a mirrored part fits it) |
| `tail` | 8 | 2x2 at the top middle of the rump grid | the top midline vertex; then toward +X | counter-clockwise seen from outside (behind) |

- The ring's vertices are the vertex group `socket.<name>`; their order is the INT point attribute
  `k9_socket_slot` (1 = start vertex). Trap: not group weights: the tail ring lies on the midline and its turn
  reverses in the mirror, so ordered weights could never pass the symmetry check.
- With no part on, the socket is closed by its own patch faces (`k9_piece` = socket-caps): no hole, no fan.
  A part replaces its patch. The patches' inner vertices (3 per ear, 1 for the tail) come LAST in the vertex
  order, so the body's vertex numbers do not depend on whether a patch is there (D-PARTS-3, step 3).
- A part steps down from 12 to its 8-vertex flap rings (D-EAR-1) inside the part, never on the head.
- The ring sizes never change. The guard fails on any count, winding or start-vertex difference.

## Quad budget

About 61k triangles after subdivision: 1,918 cage quads x 16 x 2 at Multires level 2. Every piece has a row in
`spec.json` (`k9_piece` counts on the built mesh); the guard fails a piece over its row or rows over the total.

| Piece | Quads (max) | Built in | Built now |
| --- | ---: | --- | ---: |
| trunk (body, neck, dewlap rows, rump grid) | 434 | 1a | 432 |
| legs (4 legs, paws, 16 toes) | 666 | 1a | 664 |
| head (skull, muzzle, flews and nose-roll rows) | 246 | 1a | 244 |
| face (eyes, lids, socket walls, mouth, cavity, nose pad, nostrils; cut out of the head) | 280 | 1b | 272 |
| eyeballs (2 quad spheres of 24) | 48 | 1b | 48 |
| tongue (5 rings of 8) | 40 | 1b | 40 |
| ear parts (both) | 112 | 2 | 112 |
| tail part | 84 | 2 | 84 |
| **total with parts on** | **1,918** | | |
| socket caps (only with no part; replaced by the parts) | 20 | 1a | 20 |

## Multires and shape keys (settled in step 0)

- **Every key is authored on the cage (Basis), never on a Multires level.** The Multires detail is a
  displacement over the subdivided cage, so a cage key carries the detail with it.
- **The export bakes the evaluated surface once per key** (`k9_panel.baked_surface`, unchanged), because the
  glTF export does not apply modifiers: each morph target is the detailed surface at that key's end.
- **Expression keys (1b) are head-only and stored sparse.** A key may move only head vertices (1b's guard);
  Blender's glTF exporter writes shape keys as sparse accessors where that is smaller (`export_try_sparse_sk`,
  on by default), so a head-only key costs its moved vertices, not the whole dog. Fit keys stay dense.
- **Budget** (`spec.json` `morphs`): 32 fit keys (the old 15 sliders plus flews) + at most 12 expression keys, at most 44 morph targets, and
  `detail.glb` at most 10 MB for a mid-range phone. The guard checks the key count now; the GLB size is checked
  from step 3, when the base is first exported (until then no GLB exists to measure).

## Not yet built

The parts as catalogue files the app reads, and the app's ring copy (step 3, D-PARTS-3). Expression keys are authored on the Labrador head; per-breed scaling by
`headLengthMm` (in the summary) comes with step 4. Fit-key joint offsets are written to the summary (`jointOffsetsMm`) but not yet into
any package.

Debt: the short muzzle (`fit.muzzle-length.min`) reads as a short box with a hard crease at the stop, and
with the mouth open its tongue shows through the lower jaw (an allowed shell overlap, so no gate fails);
both want a breed's own nose-roll and jaw-depth keys in step 5. The jaw is still thin in front of the
corners. The shape tables are the Labrador's (`placeholder/labrador_anatomy.py`, metres, scaled by `cage_v2.MM`),
and the trunk/leg/cap helpers are ported from the old master; when it is retired the anatomy file stays.
