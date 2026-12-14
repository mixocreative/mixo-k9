# Base mesh v2: one modular dog for every breed

Status: PLAN, owner agreed in principle 2026-12-15 ("if Fable agrees go ahead; make it clean and applicable to
all"). Replaces the Labrador-derived master (`blender/placeholder/make_labrador_cage.py`, D-MODEL-1) as the base
every breed is fitted from. Nothing here is built yet.

## Why the old master is retired
The Labrador master is one closed shell. Its ear joins the skull through a small 8-vertex ring, so no ear can have a
wide base. It has no eyelids, socket, eyeball, lips, mouth cavity or tongue, so the rig's `eye`, `eyelid.*`, `jaw` and
`tongue.*` bones have nothing to move. Four French Bulldog review rounds failed in the same places. Fitting cannot add
structure that the topology lacks.

## What every dog shares, and what differs
Every dog has the same skeleton, two eyes with lids, a mouth with lips, jaw and tongue, a neck, four legs and paws.
Breeds differ in proportion. They differ in structure only at the ears, the tail, the muzzle length and, for heavy
coats, the coat volume.

| Piece | Kind | Notes |
|---|---|---|
| Core body | one, shared | torso, neck, legs, paws; neck ring and tail socket at fixed places |
| Head, short muzzle | variant | Pug, French Bulldog, Boston, Boxer, Bulldog, Shih Tzu ... |
| Head, long muzzle | variant | Labrador, GSD, Collie, Greyhound ... |
| Ears | catalogue parts | erect, drop, rose, button, pendant: the five existing kinds (`catalogue/ears/`), rebuilt |
| Tails | catalogue parts | bob, curled, otter, plume, saber (`catalogue/tails/`), rebuilt |
| Eyeball | one shared shell per side | separate object-in-mesh, overlaps the socket |
| Tongue | one shared shell | separate, inside the mouth |
| Heavy coat | later | a fluff layer on the core, not a new skeleton |

## Sockets: how pieces join with clean quads
Every join is a ring of a FIXED vertex count at a fixed place in the loop flow. Joining merges ring to ring point for
point: no booleans, no triangles, loops continue across the seam. The joined breed is one all-quad, exactly symmetric
mesh that can be edited with X-Mirror and subdivided.

| Socket | Ring | Joins |
|---|---|---|
| Neck | N vertices (fixed in step 1) | core body ↔ either head |
| Ear root | 12 vertices, long and wide: crown down the skull side toward eye level | head ↔ any ear part |
| Tail root | M vertices | core body ↔ any tail part |

The ring counts are fixed once and never change. A guard test fails if any head, ear or tail part does not match its
socket (count, winding, and a start vertex marked by a vertex group, so a join can never twist).

## The face (both heads have the SAME face topology)
- **Eye:** orbit rings, outer lid, lid edge, inner lid rolling into a socket wall, closed back. Upper and lower lids
  meet at the corners and can close fully over the eyeball without crossing. The eyeball is a separate quad sphere
  (iris/pupil region marked as a vertex group for the colour design, `research/colour-layers-design.md`).
- **Mouth:** lip loops running back to the corners, rolling inward into gums, palate and a mouth floor: a short closed
  cavity. Rest pose is mouth closed.
- **Tongue:** a separate shell lying on the mouth floor, five rings along `tongue.01`–`.04`.
- **Muscle flow:** loops follow the face's muscle lines: rings around eyes and mouth, lines along the cheek, muzzle and
  brow, so folds and expressions bend cleanly.
- Same face topology on both heads means every expression and every app slider works on every breed.

## Rig and expressions
- **One skeleton for every dog** (owner, 2026-12-15): the same bones, names and hierarchy on every breed, head
  variant and part (`BONE_TABLE` in `blender/k9_panel.py`; the app and export depend on them). A breed changes only
  bone positions and lengths, fitted to its shape; no breed adds, drops or re-parents a bone. Ear and tail parts
  ride the shared `ear.*` and `tail.*` chains (a bob tail keeps all tail bones, just short). Eyelid bones pivot at
  the eyeball centre. A guard test fails if any breed's armature differs from `BONE_TABLE` in names or parents.
- **Shape keys** (saved as glTF morph targets) for what bones do badly: brow raise, worried brow, snarl (upper lip
  lifts), lip-corner smile, cheek puff, nostril flare. Made once per head variant on the shared face topology.
- **Weights by part tag, not bone heat.** Bone heat gives near-zero weight to shells inside the head (eyeball,
  tongue). Eyeball 100 % to `eye.L/R`; upper lip and palate no jaw weight; lower lip and floor on `jaw`, easing off at
  the corners.

## Rules carried over
- Low-poly editable quad cage + Multires (or Subdivision) + Armature; mm units (scale 0.001), true size.
- Exact left/right symmetry; Topology Mirror must work.
- Print minimums at 80 mm: ear flap ≥ 2.5 mm, ear root ≥ 4 mm, tail and legs ≥ 1 mm. Parts may sink into the body;
  overlaps are unioned at export.
- 0 crossings at rest and at every pose/slider end, except allowed overlaps (body vs eyeball, tongue).
- Generated, not hand-edited: the base is built by a script, so every vertex list, mirror map and region tag is
  regenerated from it (changing the head reorders later vertices).

## Build order, each step stopped for the owner's review sheet
1. **Core body + short-muzzle head with the full face**, joined at the neck socket. Sheet: bare mesh (wire +
   subdivided) at rest, eyes closed, eyes turned 20°, mouth open 25° with tongue out, snarl, brow raise; front, 3/4,
   side.
2. **Long-muzzle head** on the same face topology. Same sheet.
3. **Ear and tail parts** rebuilt on the sockets (five each). Sheet per part on both heads.
4. **Pipeline switch:** `make_dog.py` fits from v2 (conform to the Hunyuan target, photo judge), breed picks head,
   ears and tail. French Bulldog first (short head, erect ears, bob tail), reviewed round by round.
5. **Other breeds** one by one, each reviewed.
6. **App:** sockets replace the cut-and-union join for parts; sliders for blink, eye look, tongue and the shape keys.

## Decisions to record when built
D-BASE-2 (v2 modular base replaces D-MODEL-1's master), D-SOCKET-1 (fixed socket rings), D-FACE-1 (face topology,
eyeball and tongue shells, shape keys, tag weights).

## Open
- Shape keys and Multires: shape keys live on the base mesh; check that Multires still reshapes cleanly per breed
  with keys present, or move detail to a baked normal map.
- Whether two head variants are enough (extreme cases: Bull Terrier egg head, Borzoi).
