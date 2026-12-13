# blender/

Blender-side tools for the dog file (D-BLEND-1). Blender 5.2 LTS.

| File | What it is |
| --- | --- |
| `k9_panel.py` | **The K9 panel.** One plain-text file: open it in any text editor, copy all, paste into Blender's Text Editor, press Run. Adds the K9 tab (N sidebar): Create master rig, New dog from master, Check, Sync from master, Export selected / all. Re-run reloads it; restarting Blender removes it. Also runs headless (`--check`, `--export`, `--export-all`, `--selftest`); usage is at the top of the file. |
| `placeholder/` | **The draft Labrador: a low-poly, all-quad cage with a live Subdivision modifier.** `dogs.blend` is the source of truth; a person edits the cage in it (see below). `make_labrador_cage.py` only SEEDS the cage when the file has none (`--seed`; `--force` rebuilds and loses hand edits), renders it (`--renders`), wraps it once onto a reference surface (`--shrinkwrap ref.glb`) and re-checks the exported GLB (`--verify`); the commands and how the cage is built are at the top of the script. `labrador_anatomy.py` holds the measurements and joint positions; `make_placeholder_labrador.py` is now only the helpers the cage builder and `parts/` share (rig fit, weights, fit morphs, regions, studio, verify). Beside them: `k9_out/labrador/detail.glb` (force-added; `k9_out/` is ignored elsewhere), `labrador.placeholder.json` (what the seed made: fit morph names, joint offsets, regions), `preview.png`, `renders/` (each view smooth and as `_wire`, the cage with its edges). Everything is tagged `k9_placeholder`: a draft, nobody approved it. |
| `make_breed.py` | **A new breed from the master cage.** `blender -b --factory-startup --python make_breed.py -- "French Bulldog"` copies the Labrador cage (same topology and vertex order for every breed), stretches cage and joints to the landmarks of `reference/french-bulldog_hunyuan.glb`, wraps it on, rebuilds the 15 fit sliders, saves the breed into `placeholder/dogs.blend` (reference kept in a hidden `Reference <Breed>` collection), exports, packages `breeds/<id>/` as "<Breed> (draft)" and writes raw / cage / final pictures to `reference/compare/<id>/`. It refuses a breed that is already in the file (hand edits) unless `--force`. Where the wrap or a slider would make the surface pass through itself, the stretched Labrador shape is kept there (`wrapHeldBack` in its JSON line says how much). Traps are at the top of the script. It refuses to package a breed whose surface crosses itself at rest or at a slider's end. A breed keeps the Labrador's head unless it is in `HEAD_LIKE_MASTER` (top of the script). Faults per breed: `breeds/README.md`. Not done: per-breed joint offsets for the sliders are not written anywhere (the Labrador's in `labrador.placeholder.json` are the seed's, from before it was fitted to its reference). |
| `poses/` | **The body poses.** `pose_table.py` is the table (bone turns in degrees, names, what rests on the floor); `make_poses.py` poses the live breed, measures the contact, renders, and writes `catalogue/poses/`. See `poses/README.md`. |
| `candidates/` | The two versions built from the same brief (`candidates/BRIEF.md`) so the owner can choose: `fable/` (adopted, 50 bones) and `astra/` (48 bones). See `candidates/COMPARISON.md`. |

Self-test: `"C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python blender/k9_panel.py -- --selftest`

## Editing the Labrador (the cage)

1. Open `placeholder/dogs.blend`. Select `Labrador_PLACEHOLDER_body`, Tab into Edit Mode. You are moving
   about 1,900 quads; the Subdivision modifier (level 2) shows the smooth dog that will print. X mirror is on.
2. Keep it one closed, all-quad mesh. Modifier order stays Subdivision, then Armature. Lips and lid edges
   are sharpened with Edge Crease (Shift+E), not extra loops.
3. Paste and run `k9_panel.py`, press **Check**, then **Export**; or from a shell:
   `blender -b --factory-startup placeholder/dogs.blend --python k9_panel.py -- --export Labrador`.
   Export writes the SMOOTH surface (Subdivision applied at the viewport level) with the weights and every
   fit shape key (15 sliders, a `.min` and a `.max` each; morph normals are left out, the app does not read
   them); the cage in the file is not changed.
4. `... --python placeholder/make_labrador_cage.py -- --verify`, then package (`breeds/README.md`).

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
  `Reference` (tick it in the Outliner to see it) and pictures in `<reference folder>/compare/`. The ear
  leather, toes, lids and nostrils keep the cage's own form and ride with the skin round them.
- `parts/make_parts.py` still reads the cage's coarse vertices for its composite renders (it was written
  for the dense sculpt); it must evaluate the Subdivision first. Not done here: that folder is in work.
