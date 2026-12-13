# catalogue/ - content as data: one item, one file, its own version

`catalogue/<kind folder>/<id>/<version>.json`, kinds `poses`, `colours`, `markings`, `patterns`, `collars`,
`ears`, `tails` (spec §01 "Extension points"). Each file fits `schemas/catalogue-<kind>.schema.json`.

- **Add an item:** one new file. Nothing else changes; `tests/unit/catalogue-extension.test.ts` proves it.
- **Change an item's meaning:** a new version file beside the old one. Released versions are never deleted and
  ids are never reused or renamed. To hide an item, set `"retired": true`.
- **`index.json` is generated and not committed** (`npm run gen:catalogue`, run before dev, build and test).
  Never hand-edit it.
- An item says what it `needs` (bones, capabilities, regions); a breed without them does not list it.
- Code never names an item: the `catalogue-ids` guard fails on an id in `src/`.

Shipped so far: four body poses (`stand`, `sit`, `lie`, `play-bow`), five coat colours (`coat-*`), five ear
parts (`ear-*`) and five tail parts (`tail-*`). The Fit step lists the parts a breed has the bones for, as
its Ears and Tail rows (`src/stages/FitPanel.tsx`); a new part appears there with no code change.

**Writing a pose.** `pose.overrides.<bone>.fkDelta` is that bone's turn from rest as a quaternion `[x, y, z, w]`
**in the model's axes at rest** (+X across to the dog's left, +Y up, +Z forward), not in the bone's own axes,
so the same file means the same pose on a breed whose bones roll differently (`src/engine/pose/solveSkeleton.ts`).
A pitch of θ about X is `[sin(θ/2), 0, 0, cos(θ/2)]`: positive dips a thing that points forward (the head goes
down) and swings a thing that points down backward (a leg's paw goes toward the tail). A child bone inherits its
parent's turn, so its own value is what is added on top. List every bone the pose turns in `needs.bones`, or a
breed without them is offered a pose it cannot take. `pose.controls` presets the Pose sliders (`tailLift`…).

Trap: a folded pose passes through itself on the detail mesh, so its export is rebuilt as one solid and loses
detail finer than the voxel (DECISIONS D-SELF-2). `tests/unit/breed-evaluation.test.ts` checks each pose is a
closed one-piece surface on the floor; `npm run test:slow` exports each at every fit corner and must say Printable.

**Writing a coat colour.** `baseHex` is sRGB; it replaces the breed's own coat colour and keeps the mesh's
darker features (nose, eyes) and its lighter belly (`src/engine/colour/mixCoatColour.ts`).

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
