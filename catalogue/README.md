# catalogue/ - content as data: one item, one file, its own version

`catalogue/<kind folder>/<id>/<version>.json`, kinds `poses`, `colours`, `markings`, `patterns`, `collars`,
`ears`, `tails` (spec §01 "Extension points"). Each file fits `schemas/catalogue-<kind>.schema.json`.

- **Add an item:** one new file. Nothing else changes; `tests/unit/catalogue-extension.test.ts` proves it.
- **Change an item's meaning:** a new version file beside the old one. Released versions are never deleted and
  ids are never reused or renamed. To hide an item, set `"retired": true`.
- **`index.json` is generated and not committed** (`npm run gen:catalogue`, run before dev, build and test).
- **A test catalogue can stand in for this folder** on the dev server and in tests (never in a build):
  `K9_CATALOGUE_ROOT=<folder>` (vite.config.ts, `tests/unit/breed-evaluation.test.ts`), a whole catalogue with its
  own `index.json` (`node tools/build-catalogue-index.mjs <folder>`). Base v2's parts are tried that way
  (`.tmp/dogbuild/v2/catalogue`, `blender/base_v2/export_parts_v2.py`) before any of them comes here.
  Never hand-edit it.
- An item says what it `needs` (bones, capabilities, regions); a breed without them does not list it.
- Code never names an item: the `catalogue-ids` guard fails on an id in `src/`.

Shipped so far: twenty body poses (standing, moving, sitting, lying and others; `blender/poses/README.md`),
fifteen coats (`coat-*`), thirteen coat patterns (`pattern-*`), five ear parts (`ear-*`) and five tail parts
(`tail-*`). The Fit step lists the parts a breed has the bones for, as
its Ears and Tail rows (`src/stages/FitPanel.tsx`); a new part appears there with no code change. A part's names (en, zh-Hant, ja) live in `blender/parts/part_shapes.py` and
`make_parts.py` writes all three; the Pose step shows each pose as a tile with its thumbnail and a note when `groundContact.freeStanding` is false.

**Writing a pose.** `pose.overrides.<bone>.fkDelta` is that bone's turn from rest as a quaternion `[x, y, z, w]`
**in the model's axes at rest** (+X across to the dog's left, +Y up, +Z forward), not in the bone's own axes,
so the same file means the same pose on a breed whose bones roll differently (`src/engine/pose/solveSkeleton.ts`).
A pitch of θ about X is `[sin(θ/2), 0, 0, cos(θ/2)]`: positive dips a thing that points forward (the head goes
down) and swings a thing that points down backward (a leg's paw goes toward the tail). A child bone inherits its
parent's turn, so its own value is what is added on top. List every bone the pose turns in `needs.bones`, or a
breed without them is offered a pose it cannot take. `pose.controls` presets the Pose sliders (`tailLift`…).

**Pose files are written by `blender/poses/make_poses.py`, not by hand**, from the table in
`blender/poses/pose_table.py`: it poses the live breed, checks that what should touch the floor does, renders
it, and writes the item with its `thumbnail` (`<version>.png`) and `groundContact`: `touches` (the parts on the
print bed, in English), `freeStanding` (false = it tips over without the base or a support: trot and gallop) and a `note`. Both are measured on the draft Labrador at the default fit.
`sit`, `lie` and `play-bow` are at version 2; version 1 of each is `retired` and still loads for the projects
that reference it.

Trap: a folded pose passes through itself on the detail mesh, so its export is rebuilt as one solid and loses
detail finer than the voxel (DECISIONS D-SELF-2). `tests/unit/breed-evaluation.test.ts` checks each pose is a
closed one-piece surface on the floor; `npm run test:slow` exports each at every fit corner and must say Printable.

**Writing a coat.** `hex` is sRGB; it replaces the breed's own coat colour and keeps the mesh's darker features
(nose, eyes) and its lighter belly (`src/engine/colour/mixCoatColour.ts`). A coat of several colours also
names a pattern, `"pattern": "<id>@<version>"`, and may recolour its slots, `"slots": { "<slot id>": "#rrggbb" }`:
black and tan is black, the tan-points pattern, and its `points` slot in tan. Choosing the coat puts both on the
dog; the person can change either afterwards.

**Writing a pattern** (DECISIONS D-COLOUR-1, schema `catalogue-pattern.schema.json`). A pattern is data for the
`stencil` generator (`src/engine/colour/stencil.ts`): no code. `params.slots` are its colours (id, name, default
hex); `params.layers` are laid in order, each a `slot`, a `mask` saying where it goes (0…1 per vertex), and
optionally `opacity` and `warp` (bends the mask by noise so an edge wanders as fur does). Masks:
- `{ "bones": ["forearm*", "front_paw*"], "from": 0.3, "to": 0.6 }`: the share of the vertex's skin weight on
  those bones of the shared rig (a trailing `*` matches `.L` and `.R`), ramped.
- `{ "axis": "y", "from": 0.4, "to": 0.3 }`: a place in the body's box. `y` 0 floor to 1 top, `z` 0 tail end to
  1 nose end, `x` -1 right to 1 left, `side` 0 the midline to 1 the widest point. `from` above `to` covers the
  low side.
- `{ "near": "eye.L", "offset": [0, 0.03, 0], "radius": 0.03, "soft": 0.6, "both": true }`: a soft ball round a
  bone, in body heights; `both` mirrors it.
- `{ "noise": { "scale": 11, "octaves": 3, "from": 0.6, "to": 0.64 } }`: seeded noise, `scale` features per body
  height, optionally `stretch`ed per axis (brindle's stripes). The Shuffle key changes the seed.
- `{ "all": [...] }`, `{ "any": [...] }`, `{ "not": ... }` combine them.
Everything is measured on the breed's REST mesh in shares of its own box and its own bones, so one pattern fits
every breed and follows any fit and pose. List the bones the masks name in `needs.bones`.
Trap: a soft edge is a `from`/`to` a little apart plus a small `warp`; a hard edge looks like a sticker.
`tests/unit/breed-evaluation.test.ts` fails a layer that marks none of a breed, or nearly all of it. Look at a
new pattern on the dog before shipping it: the test cannot tell a saddle from a blob.

**An ear or tail part (D-PARTS-1)** is three files: `<version>.json`, its solid `<version>.glb` and a thumbnail
`<version>.png`. They are written by `blender/parts/make_parts.py`, never by hand. The shape is the part's cage in
`blender/parts/parts.blend`: edit it there, run the export (`blender/README.md`). The solid is one closed mesh in the
master rig's space, its root at the head of `attachBone`, skinned to joints named as `chain`; an ear is the left
ear and the right one is its mirror in X. `lengthReferenceM` is the master chain length it was sized for, so a
breed scales it by its own fitted chain length over that. `hides` names the breed's own sculpted ear or tail skin
the part replaces. `needs.bones` is what lists it for a breed today; `needs.chains` says the same in the rig's
words for when breeds declare chains.

What the app reads of a part today (`src/engine/parts/`, DECISIONS D-PARTS-2): the GLB (its mesh, its joints'
names and rest places, its weights), `sides`, `solid`, `thumbnail`, `needs.bones` and `name`. Not yet read:
`hides` (no package ships the `*-own` masks, so the breed's own ear or tail is found by its skin weights) and
`lengthReferenceM` (it counts the last bone to its tip, which a GLB does not carry; both chains are measured
joint to joint instead). `name` has `zh-Hant` and `ja` beside `en`.

Trap: the `zh-Hant` and `ja` names were added to the files by hand. `make_parts.py` writes `name.en` only, so
its next export drops them until its part table carries all three.

Trap: an id is checked against every string in `src/` (the `catalogue-ids` guard), so a part called `button` or
`drop` would fail the build on the first `"button"` in a component. That is why parts are `ear-*` and `tail-*`.
