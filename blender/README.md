# blender/

Blender-side tools for the dog file (D-BLEND-1). Blender 5.2 LTS.

| File | What it is |
| --- | --- |
| `k9_panel.py` | **The K9 panel.** One plain-text file: open it in any text editor, copy all, paste into Blender's Text Editor, press Run. Adds the K9 tab (N sidebar): Create master rig, New dog from master, Check, Sync from master, Export selected / all. Re-run reloads it; restarting Blender removes it. Also runs headless (`--check`, `--export`, `--export-all`, `--selftest`); usage is at the top of the file. |
| `placeholder/` | **The draft Labrador: a low-poly, all-quad cage with a live Subdivision modifier.** `dogs.blend` is the source of truth; a person edits the cage in it (see below). `make_labrador_cage.py` only SEEDS the cage when the file has none (`--seed`; `--force` rebuilds and loses hand edits), renders it (`--renders`), wraps it once onto a reference surface (`--shrinkwrap ref.glb`) and re-checks the exported GLB (`--verify`); the commands and how the cage is built are at the top of the script. `labrador_anatomy.py` holds the measurements and joint positions; `make_placeholder_labrador.py` is now only the helpers the cage builder and `parts/` share (rig fit, weights, fit morphs, regions, studio, verify). Beside them: `k9_out/labrador/detail.glb` (force-added; `k9_out/` is ignored elsewhere), `labrador.placeholder.json` (what the seed made: fit morph names, joint offsets, regions), `preview.png`, `renders/` (each view smooth and as `_wire`, the cage with its edges). Everything is tagged `k9_placeholder`: a draft, nobody approved it. |
| `make_breed.py` | **A new breed from the master cage.** `blender -b --factory-startup --python make_breed.py -- "French Bulldog"` copies the Labrador cage (same topology and vertex order for every breed), warps cage and joints so its landmarks meet those of `reference/french-bulldog_hunyuan.glb` (`breed_landmarks.py`), wraps the body on (not onto the reference's ears and tail: those are parts), rebuilds the 15 fit sliders, adds the detail layer (below), saves the breed into `placeholder/dogs.blend` (reference kept in a hidden `Reference <Breed>` collection), exports, writes `k9_out/<id>/breed.json` (the breed's default ear and tail parts), packages `breeds/<id>/` as "<Breed> (draft)" and writes reference / cage / final pictures (side, three-quarter, head) to `reference/compare/<id>/`. It refuses a breed that is already in the file (hand edits) unless `--force`. Where the wrap, the detail or a slider would make the surface pass through itself, the warped Labrador shape is kept there (`wrapHeldBack` and `detail.heldBack` in its JSON line say how much). It refuses to package a breed whose surface crosses itself at rest or at a slider's end. Per-breed tweaks are four tables at the top of the script: `COAT` (detail smoothing), `TAIL_OVER_BACK` (tail curled on the croup), `HEAD_UNREADABLE` (head under coat or turned: keeps the master's head, placed and sized), `DEFAULT_PARTS`. `k9 package` refuses a rebuilt breed under its old id when its triangles changed (the export splits each quad on its shorter diagonal, so a new shape is often a new topology hash): see `breeds/README.md`. Traps are at the top of the script. Faults per breed: `breeds/README.md`. Not done: per-breed joint offsets for the sliders are not written anywhere (the Labrador's in `labrador.placeholder.json` are the seed's, from before it was fitted to its reference). |
| `breed_landmarks.py` | **Where a standing dog's landmarks are, and the warp between two dogs.** Plain numpy, no Blender (`python breed_landmarks.py` runs its self-check). Finds nose, stop, skull, nape, throat, forechest, jaw, back, belly, rump, tail, the trunk's and head's half widths and each leg's lines from a surface and its middle-plane outline; builds the thin-plate warp that carries the master's landmarks onto a reference's; says which reference points are tail or ear. What it cannot find (eyes, ear roots, single joints) and its traps are at the top of the file. |
| `poses/` | **The body poses.** `pose_table.py` is the table (bone turns in degrees, names, what rests on the floor); `make_poses.py` poses the live breed, measures the contact, renders, and writes `catalogue/poses/`. See `poses/README.md`. |
| `candidates/` | The two versions built from the same brief (`candidates/BRIEF.md`) so the owner can choose: `fable/` (adopted, 50 bones) and `astra/` (48 bones). See `candidates/COMPARISON.md`. |

Self-test: `"C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python blender/k9_panel.py -- --selftest`

## Editing the Labrador (the cage)

1. Open `placeholder/dogs.blend`. Select `Labrador_PLACEHOLDER_body`, Tab into Edit Mode. You are moving
   about 1,900 quads; the Multires modifier (level 2) shows the smooth dog that will print. X mirror is on.
2. Keep it one closed, all-quad mesh. Modifier order stays Multires (the detail layer; on a freshly seeded
   cage, Subdivision), then Armature. Lips and lid edges are sharpened with Edge Crease (Shift+E), not extra loops.
3. Paste and run `k9_panel.py`, press **Check**, then **Export**; or from a shell:
   `blender -b --factory-startup placeholder/dogs.blend --python k9_panel.py -- --export Labrador`.
   Export writes the SMOOTH surface (Multires or Subdivision applied at the viewport level) with the weights and every
   fit shape key (15 sliders, a `.min` and a `.max` each; morph normals are left out, the app does not read
   them); the cage in the file is not changed.
4. `... --python placeholder/make_labrador_cage.py -- --verify`, then package (`breeds/README.md`).

## The detail layer (Multires)

A 1,918-quad cage under plain Subdivision cannot hold a face or a muscle. So every dog's cage carries a
**Multiresolution modifier, 2 levels**, in the Subdivision's place: the same smooth surface, plus detail taken
from the breed's reference (each point of the smooth surface moved along its normal onto the reference skin,
at most 3 % of the dog's height, evened out to drop a coat's lumps, the same on both sides).
`make_breed.py` adds it to a breed; `make_labrador_cage.py -- --detail` adds it to the Labrador (from the reference `--shrinkwrap` left in the file).

- **You still edit the cage.** The cage is the Multires base mesh: Edit Mode moves it and the detail follows.
  To change the detail itself, sculpt (Sculpt Mode works on the Multires level shown).
- **Fit sliders still work.** Multires keeps its detail relative to the smooth surface, so a shape key that
  moves the cage carries the detail along. Measured on the Labrador: a key's move through Multires differs
  from the same move through plain Subdivision by 0.02 mm on average (1.6 mm at worst, where a bump turns).
  Export bakes each key through the modifier, as before.
- **2 levels, not 3.** Level 2 is 61,376 triangles, as before: a `detail.glb` of 7.9 MB that the app reads
  in about 25 ms and exports standing in under a second (measured 2026-12-14, all 22). Level 3 is 245,504
  triangles and a `detail.glb` of about 32 MB with its 30 fit morphs: 22 breeds would be over
  `BREEDS_BUDGET_MB` (700). Level 3 was not built or timed.
- `--detail` refuses a dog that already has a Multires (it may hold sculpting); `--force` replaces it.
  No detail is put on eyes, nose pad, ears, tail and toes (the cage's own forms), nor taken from the
  reference's ears and tail.
- Trap: never remove a Multires with `modifiers.remove()` in a script; the detail stays in the mesh and the
  next Multires wears it. `make_labrador_cage.swap_smoothing` uses the operator, which deletes it.

Marking regions: the cage carries vertex groups `region.mark.*` (chest, blaze, muzzle, eyebrow.L/.R, sock.front.L/.R,
sock.hind.L/.R, belly, saddle, tail-tip). `make_labrador_cage.py -- --marks` draws them on the Labrador and copies them,
vertex for vertex, to every breed in the file; repaint them in Weight Paint if a mark sits wrong. Export writes each as
the vertex attribute `_REGION_MARK_<NAME>` (float 0..1) of `detail.glb`. `preview.glb` does not carry them (gltfpack
drops custom attributes).

Traps:
- The smooth surface must not pass through itself, at rest or at the end of any fit slider (the app has to
  rebuild a dog that does, which takes seconds per export). `--seed` refuses to save one and `--verify` counts
  the crossings of the exported file; after hand edits, run `--verify`.
- The fit sliders are `FIT_IDS` in `make_placeholder_labrador.py`; the app shows a slider for every
  `fit.<id>.min`/`.max` pair it finds, labelled from `src/ui/locale.ts` (`fitControl.fit.<id>`), else by its id.
- Moving cage vertices moves the basis only if you edit with the Basis shape key selected, and the fit keys
  do not follow a large reshape by themselves: check each `fit.*` key after one.
- The joints are not refitted when the shape changes. After a big reshape, move `Labrador_rig`'s bones in
  Edit Mode (never rename them) and repaint or re-run automatic weights.
- `--shrinkwrap` is a one-off, never part of a build. It leaves the reference in the hidden collection
  `Reference` (tick it in the Outliner to see it) and pictures in `<reference folder>/compare/labrador/`. The ear
  leather, tail, toes, lids and nostrils keep the cage's own form and ride with the skin round them.
- `parts/make_parts.py` still reads the cage's coarse vertices for its composite renders (it was written
  for the dense sculpt); it must evaluate the Subdivision first. Not done here: that folder is in work.
