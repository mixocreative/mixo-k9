# catalogue/ - content as data: one item, one file, its own version

`catalogue/<kind folder>/<id>/<version>.json`, kinds `poses`, `colours`, `markings`, `patterns`, `collars`
(spec §01 "Extension points"). Each file fits `schemas/catalogue-<kind>.schema.json`.

- **Add an item:** one new file. Nothing else changes; `tests/unit/catalogue-extension.test.ts` proves it.
- **Change an item's meaning:** a new version file beside the old one. Released versions are never deleted and
  ids are never reused or renamed. To hide an item, set `"retired": true`.
- **`index.json` is generated and not committed** (`npm run gen:catalogue`, run before dev, build and test).
  Never hand-edit it.
- An item says what it `needs` (bones, capabilities, regions); a breed without them does not list it.
- Code never names an item: the `catalogue-ids` guard fails on an id in `src/`.

Shipped so far: four body poses (`stand`, `sit`, `lie`, `play-bow`) and five coat colours (`coat-*`).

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
