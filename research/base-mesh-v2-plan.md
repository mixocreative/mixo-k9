# Base mesh v2: one modular dog for every breed

Status: PLAN v2, building. The owner agreed on 2026-12-15 with the words "go ahead; make it clean and applicable to
all; same bones for everyone". An Opus review on 2026-12-15 returned "agree with changes", and those changes are folded
in below. Fable re-checks the plan, and the step 1 sheet, before step 2 starts.

This plan replaces the Labrador-derived master (`blender/placeholder/make_labrador_cage.py`, D-MODEL-1) as the base
that every breed is fitted from.

## Why the old master is retired
The Labrador master is one closed shell.
- Its ear joins the skull through a small 8-vertex ring, so no ear can have a wide base.
- It has no eyelids, socket, eyeball, lips, mouth cavity or tongue. The rig's `eye`, `eyelid.*`, `jaw` and `tongue.*`
  bones have nothing to move.
- Four French Bulldog review rounds failed in the same places.
- Fitting cannot add structure the topology lacks. Multires cannot add an overhang the cage lacks either.

## The pieces
Every dog has the same skeleton, two eyes with lids, a mouth with lips, jaw and tongue, a neck, four legs and paws.
Breeds differ in proportion. Structure differs only at the ears and the tail, and for heavy coats in coat volume.

| Piece | Kind | Notes |
|---|---|---|
| Body + head | ONE mesh, one vertex order for every breed | short and long muzzle are two shapes (fit presets / a muzzle-length key) of the same head, not two meshes |
| Ears | catalogue parts | erect, drop, rose, button, pendant (`catalogue/ears/`), rebuilt on the ear socket |
| Tails | catalogue parts | bob, curled, otter, plume, saber (`catalogue/tails/`), rebuilt on the tail socket |
| Eyeball | shared shell per side | separate, overlaps the socket |
| Tongue | shared shell | separate, inside the mouth |
| Heavy coat | later | a fluff layer on the body, not a new skeleton |

Why one head, not two: the paint moves by index between breeds, one set of shape keys serves every breed, and
`topologyRevision` stays the same across breeds.

The head carries the loops that only some breeds use; a lean breed just flattens them:
- flews and jowls: two extra loop rows along the upper lip (Basset, Mastiff, Boxer);
- a nose-roll band (Pug, Bulldog);
- dewlap loops under the throat.

## Sockets: clean quad joins
Every socket is the outline of a quad patch on the body, at a fixed place in the loop flow. A vertex group marks its
ring and the point attribute `k9_socket_slot` its start vertex and winding (built: not group weights, which a midline
ring cannot keep symmetric), so a join can never twist.

| Socket | Ring | Notes |
|---|---|---|
| Ear root | 12 vertices, outline of a 4×2 patch, long and wide from the crown down the skull side toward eye level | Enough for erect, rose and pendant ears: a pendant root is the same patch squashed thin. The part steps down from 12 to its 8-vertex flap rings (D-EAR-1) INSIDE the part, never on the head. |
| Tail root | 8 vertices, outline of a 2×2 patch on the rump | |
| (Neck) | no socket: body and head are one mesh | |

The ring sizes are fixed once and never change. A guard test fails if any part does not match its socket in count,
winding or start vertex. With no part on it, a socket closes with its own patch faces, so there is no hole-cap fan.

**In Blender,** for editing, the parts are joined to the body by merging ring to ring: one all-quad, exactly
symmetric mesh that X-Mirror can edit and Subdivision can smooth.

**In the app** (D-PARTS-3, replaces `cutOwnSkin` and the caps in `src/engine/parts/joinParts.ts`):
- The export splits the mesh back at the socket rings. The body+head ships as one mesh and each ear or tail part as
  its own piece on the same skin.
- The app copies the posed ring positions onto the part's root ring.
- Swapping a part never changes the body's `topologyRevision`, and paint is stored per piece.
- At export the rings weld by position. The voxel union is only for the allowed overlaps: eyeball, tongue, ears
  sunk into the head, a curled tail lying on the back.
- Built in the app 2026-12-15 (DECISIONS D-PARTS-3): a socket base is found by its chain holding no skin and its
  own-part tag marking the patch; a part with one open root ring of the rim's count seats (patch cut, no cap, ring
  copied from the posed skin); a closed v1 part stands on the patch for the union. The ring order comes from
  position, not `k9_socket_slot` (the GLB carries no point attributes). Still open: the v2 parts are not exported
  to the catalogue, the preview mesh has no tags, paint per piece.

## The face
- **Eye:**
  - Orbit rings, outer lid, lid edge with a supporting loop (so subdivision does not shrink the lid back), an inner
    lid rolling into the socket wall, and a closed back.
  - Upper and lower lids meet at the corners.
  - The eyeball is a separate quad sphere. Its iris and pupil region is a vertex group, for
    `research/colour-layers-design.md`.
- **Mouth:**
  - Lip loops run back to the corners and roll inward into gums, palate and floor: a short closed cavity.
  - At rest the lips are SLIGHTLY APART. Lips that touch cross after subdivision.
  - Lower lip and floor are weighted to `jaw`, easing off toward the corners. The upper lip and palate get no jaw
    weight.
- **Tongue:** a separate shell on the cavity floor, five rings along `tongue.01`–`.04`.
- **Muscle flow:** loops follow the face's muscle lines: rings around the eyes and mouth, and lines along the cheek,
  muzzle and brow.
- **Weights by part tag, not bone heat.** Bone heat gives near zero to shells inside the head. Each eyeball is 100 %
  `eye.L`/`eye.R`.

## Skeleton: one for every dog (owner, 2026-12-15)
- Every breed and part has the same bones, names, hierarchy and count (`BONE_TABLE` in `blender/k9_panel.py`; the app
  and export depend on it).
- A breed changes only bone positions, lengths and, per part, direction and roll. A pendant ear's chain points down,
  an erect one's points up.
- No breed adds, drops or re-parents a bone. A guard test fails on any difference in names or parents.
- Curled tails are modelled curled, with the bones laid along the curl. A bob tail keeps all five tail bones, each at
  least a minimum length (guard test).
- The eyelid bones pivot on the eye's corner line, on the gaze just ahead of the eyeball centre (changed in 1b, D-FACE-1: pivoting at the centre puts the corners 90 deg off the gaze). The upper lid may follow the eye's up and down turn.
- The "ears back" and "tail up" sliders are defined in each socket's own frame, not along the bone, so a slider means
  the same thing on every part.

## Expressions: bones plus shape keys
- **Bones** for the big moves: jaw, eyes, lids, tongue, ears.
- **Shape keys** (glTF morph targets) for brow raise, worried brow, snarl, lip-corner smile, cheek puff and nostril
  flare. They are authored once on the shared head.
- **Each key is scaled per breed by head length.** A key moves a fixed number of mm, so a Labrador-sized snarl would
  be about 3× too big on a Chihuahua.
- **Multires and keys** (settle in step 0, before any key is authored):
  - Export does not apply modifiers, so detail must be baked into each morph target.
  - Expression keys are stored sparse and head-only.
  - A guard test checks the GLB size and morph count against a mid-range phone budget.

## Quad budget
About 61k triangles after subdivision is about 1,918 cage quads at Multires level 2. The eyelids, cavity, eyeballs,
tongue and parts must all fit inside it. Each piece gets a quad count, enforced by a guard test. Step 0 writes the
table.

## Gates (every review sheet lists these numbers as pass/fail, not only renders)
- 0 crossings at rest and at every pose and slider end, apart from the allowed overlaps.
- Blink = 1: lid gap ≤ 0.1 mm and no lid crossing after subdivision.
- Eye turned ±20°: the eyeball never pokes through a lid.
- Mouth open 25° with the tongue out: no crossing.
- Print minimums at 80 mm: ear flap ≥ 2.5 mm, ear root ≥ 4 mm, tail and legs ≥ 1 mm.
- Exact symmetry (≤ 0.01 mm). mm units (scale 0.001), true size.

## Build order
Built so far: steps 0, 1a and 1b (2026-12-15, `blender/base_v2/`, D-BASE-2, D-SOCKET-1, D-FACE-1). Changed in 1b: the lids pivot on the eye's corner line, not at the eyeball's centre (D-FACE-1); a `fit.flews` key was added (32 fit keys) so the mouth gate can be checked with the flews at their fullest. Step 2 built (parts on the sockets, `parts_v2.py`); its budget rows moved to ear-parts 112 (both ears) and tail-part 84 (ten rings: a curl of 300 deg needs them), the others trimmed to their built counts. Step 3 started headless (`blender/base_v2/README.md` "Step 3"): the base exports, packages and passes the app engine's breed rows; the one-piece pose rule counts the shells by an allowlist (`src/engine/export/allowedShells.ts`); D-PARTS-3 is built in the app (seat on boxes; no v2 part in the catalogue yet); the phone run is not done. Quality pass on the face (2026-12-15): rounded mandible, one jaw field, tongue kept inside (new gate), padded short muzzle, almond eye under a brow ridge (README "Step 1b"). Quality round 2 (2026-12-15): a gentler short-muzzle map, the mouth cavity carried with its lip and a throat at its back, shoulder and hip faces evened along the surface, a coat material with COLOR_0 on the base (README "Step 1b", "Step 3"); the hanging ears lie on the head (`HUG`) and the ear check poses are out / forward / back; the ten parts exported to a test catalogue (`K9_CATALOGUE_ROOT`) seat and export Printable in the app (README "Step 2", "Step 3"). Step 4 started (2026-12-15, `blender/make_dog_v2.py`, D-FIT-2): Labrador and French Bulldog fit from the v2 base with sheets at `.tmp/dogbuild/v2-step4_*.jpg`; not passing yet (key taming, the French Bulldog's mouth, the bob tail), so old `make_dog.py` stays the shipped path. Step 4b (2026-12-15, D-FIT-2): the head fitted face-safe (affine + one smooth field + photo landmarks; face loops never pulled one by one), eyes and tongue from the base, bat ears from the front photos' outline, key ends tamed: both dogs 0 crossings at rest and at every key end, blink 0.024 mm; sheets `.tmp/dogbuild/v2-step4b_*.jpg`. Still open (D-FIT-2 "Not yet"): the Labrador's head (10.9 mm, old 1.39), the open-mouth and tongue gates, the base's lip slit at rest, the bat ear's root on the side socket.

**Owner decision 2026-12-15 ("Retopo each raw dog", DECISIONS D-HEAD-RETOPO):** each dog's HEAD is retopologised
from its own raw multiview target; the body stays the v2 fit. Order per dog: R1 a quad head that reads as the photo
(owner judges the likeness sheet) -> R2 eyes and mouth cut in at the photo landmarks -> R3 the face rig (lids, jaw,
tongue) on the one skeleton -> weld at the neck ring. R1 built for the French Bulldog (`blender/retopo_head.py`, sheet
`.tmp/dogbuild/r1-frenchie_head.jpg`): skull, muzzle, nose roll and flews read as the target. R1b (2026-12-15, D-EAR-3, sheet
`.tmp/dogbuild/r1b-frenchie_ears.jpg`): the ears rebuilt as cupped bat ears from the front photo's outline, temple
stumps gone; from the front they read as the photo's, from 3/4 and the side still thick and blunt-tipped (print rule).
R1c (2026-12-15, D-EAR-4, sheet `.tmp/dogbuild/r1c-frenchie_ears.jpg`): the ears thin (6 / 3 mm model, true to the target)

R2 (2026-12-15, D-FACE-R2, sheet `.tmp/dogbuild/r2-frenchie_face.jpg`): `blender/retopo_face.py` (rules in `face_cut.py`) cuts open eyes at the photo's triangulated eye landmark (separate eyeballs, lid loops, socket) and a mouth line with corners, a closed cavity and a tongue into the R1 head. All gates pass on the French Bulldog. R2 lost the R1 likeness (owner/coordinator by eye: wrinkles faded, a smile slit across the muzzle, small holey eyes with a heavy rim). R2b (2026-12-15, sheet `.tmp/dogbuild/r2b-frenchie_face.jpg`): detail kept everywhere but the cut's own faces and a 3.5 mm band, the lip line on the target's flews' edge and sealed, the eyes larger, proud, dark, with a soft rim. All gates pass. R2c (sheet `.tmp/dogbuild/r2c-frenchie_face.jpg`): the lip row laid under the flews' edge, corners down, lips meeting as a crease; all gates pass; a modest gain, a pale lip rim still reads. R2e (owner, 2026-12-15): all dogs are modelled mouth closed and a person cuts the mouth; the face cut makes eyes only (`--mouth` keeps the automatic cut); sheet `.tmp/dogbuild/r2e-frenchie_face.jpg`, all gates pass. R2f: Labrador eyes only (sheet `.tmp/dogbuild/r2-labrador_face.jpg`), all gates pass, French Bulldog unchanged. Superseded next (kept for `--mouth`): the mouth still shows a thin seam with small ledges at the corners from the front, the eyes still read a little small and set in from 3/4; then a long-muzzle breed; R3 rigs the lids and jaw.
and cupped into the photo's conch, their foot kept on the skull (no seam), the crown's detail faded near them; they read as
the photo's from the front, 3/4, side and rear 3/4; the print rule moves to the export (next step written in D-EAR-4).
R1 Labrador (2026-12-15, D-EAR-5, sheet `.tmp/dogbuild/r1-labrador_head.jpg`): head from the mv run laid on the side-run body (`reference/mv_head_target.py`), drop ears read off the side depth and hung flat on the cheek, the body's neck eased in to the head's; all gates pass; reads as a Labrador (broad skull, stop, muzzle, drop ears), ears a little small. Next: R2 eyes and mouth on a long muzzle.
Open consequences: paint, parts and sliders across dogs whose heads differ in topology; the fit keys do not exist on
an R1 head; the shared face of steps 1b-4b is no longer what ships.

0. **Spec and guards.** No visual review.
   - Socket spec, quad budget table, the Multires-and-keys decision.
   - Eyelid pivots updated in `BONE_TABLE` (positions only).
   - Guard tests: skeleton, sockets, budget.
1. **Core first, then the face.** Each sub-step stops for the owner's sheet.
   - 1a: core body plus head mesh with a stand-in face, the sockets closed, and the fit keys.
   - 1b: the full face (eyes, lids, eyeball, mouth, cavity, tongue, flews, nose roll), the expression keys, and the
     gate numbers.
2. **Ear and tail parts** rebuilt on the sockets, five each. Sheet per part.
3. **One dog end to end in the app,** proving the whole chain before mass fitting: paint, sliders, part swap, export,
   phone.
4. **Pipeline switch.**
   - `make_dog.py` fits from v2; each breed picks its head shape, ears and tail.
   - A Labrador regression goes first, to compare v2 directly with v1.
   - Then the French Bulldog: short muzzle, erect ears, bob tail, reviewed round by round.
5. **The other breeds,** one by one, each reviewed. Bull Terrier and Borzoi early, as the extreme cases.
6. **App sliders** for blink, eye look, tongue and the expression keys.

## Decisions to record when built
- D-BASE-2: the v2 modular base.
- D-SOCKET-1: fixed socket rings.
- D-FACE-1: face topology, shells, keys and tag weights.
- D-PARTS-3: parts kept as separate pieces in the app.

## Later
Teeth and canines as a separate shell.
