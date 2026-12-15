# blender/

Blender-side tools for the dog file (D-BLEND-1). Blender 5.2 LTS.

| File | What it is |
| --- | --- |
| `k9_panel.py` | **The K9 panel.** One plain-text file: open it in any text editor, copy all, paste into Blender's Text Editor, press Run (dogs.blend also carries a copy as the Text block `k9_panel.py`). Adds the K9 tab (N sidebar): Create master rig, New dog from master, a **Dog** dropdown of every dog in the file, Check, Sync from master, Export (the chosen dog) / Export all. It shows the full output path before exporting and writes `export-settings.json` and `HOW-TO-USE.txt` beside every `detail.glb`. Re-run reloads it; restarting Blender removes it. Also runs headless (`--check`, `--export`, `--export-all`, `--selftest`); usage is at the top of the file. |
| `MANUAL-EXPORT.md` | **Exporting a dog by hand**, for a person with no other help: with the panel, with `npm run export:dog`, and menu by menu if the panel is broken (the glTF settings, and how to bake the fit shape keys by hand). Which object is the dog; dog names and package ids. Copied into dogs.blend as the Text block `README_K9`. |
| `to_mm.py` | Converts a dog file modelled in metres to the mm file D-UNITS-1 asks for (geometry, shape keys, rigs x1000; unit scale 0.001). Once per file; refuses a Multires mesh. `-- --selftest`. |
| `embed_text.py` | Refreshes those two Text blocks in dogs.blend from the repo files: `blender -b --factory-startup placeholder/dogs.blend --python embed_text.py`. Run it after editing `k9_panel.py` or `MANUAL-EXPORT.md`. It saves the file. |
| `make_dog.py` | **Each breed's one mesh** (DECISIONS D-MODEL-1; "The dog mesh" below). `blender -b --factory-startup --python make_dog.py -- "French Bulldog"` (or `--ready`: every breed whose 8 photos exist): shapes the master's 1,918-quad layout onto the breed's `<Breed>_target` (body, legs one by one, paws evened first), lays ears and tail (astra-review's template, the target's own, or the master's; thickened to print), sets the eyes where the photos put them (`EYES`) and carves them, fits the base so its Subdivision meets the target, lays a Multires detail on the target, tames each fit key where its end would make the dog cross itself, moves the joints, tags the own ears and tail, measures (distance both ways, crossings at rest and every slider end, thinnest parts at 80 mm), saves, Checks and exports. Prints one JSON line and a `CROSSINGS` line. Refuses a breed without its 8 photos or already built (hand edits) unless `--force`; `--no-export`, `--blend other.blend`. Per-breed tables at the top: `PART_SOURCE`, `EYES`, `HEAD_FIXES`. Every "why" and every tried-and-dropped way is in the docstrings. `-- --selftest` checks its pure rules (tail and ear thickening caps, the 8-photo gate, the `EYES` table) without a dog file. |
| `make_dog_v2.py` | **Plan step 4: a breed's dog from the v2 base** (DECISIONS D-FIT-2). `B --python make_dog_v2.py -- <breed-id> [--base base_v2.blend] [--out <id>.blend]` (default out `.tmp/dogbuild/v2/step4/<id>.blend`; never `breeds/`). Breeds in `BREEDS` (labrador, french-bulldog: ear and tail part, target, which parts are laid on the target). Merges the parts on the sockets (with the base's skin, so hanging ears hug), fits the 32 keys and the skeleton, conforms the body, fits the head face-safe (one affine, then one smooth field on the target and the photo landmarks; lips, lids, nose and cavity never pulled one by one), lays eyes and tongue from the base, draws an upright ear from the front photos' outline, Multires (face loops plain), tames every key end, measures with `make_dog.py`'s own measures and the base's face gates (blink, eye turn, mouth open with tongue). `model_landmarks` gives `reference/photo_sheet.py` the landmarks of a v2 dog. Old `make_dog.py` stays until a v2 breed passes; then `make_dog.py`'s master-only code (EYES carving, PART_SOURCE, HEAD_FIXES, master tags) is what goes. |
| `fit_v2.py` | Pure numpy rules for `make_dog_v2.py`: bounded key solve (`solve_fit`), similarity, mirror-keeping affine (`mirror_affine`), the smooth face field (`smooth_moves`), inverse-distance follow, laying a part's rings along a target part (`shape_rings`), an upright ear from its outline (`outline_ear`, `align_slots`). `python fit_v2.py` runs its self-test. |
| `retopo_head.py` | **Plan step R1 (D-HEAD-RETOPO): a dog's head retopologised from its own raw target.** `B <fitted.blend> --python retopo_head.py -- "<Breed>" --out <r1.blend> [--n 10] [--neck 396] [--no-detail]` (the fitted file is `make_dog_v2.py`'s). Cuts the fitted body at a neck ring, lays a quad box head (eye loops, neck hole welded to the ring) on the target's head, fits its subdivided surface, untangles, adds a Multires detail, builds each ear as a closed, cupped bat-ear (or hanging drop-ear) piece whose wall holds the print rule at 80 mm (D-EAR-4 reversed 2026-12-16: `ear_sheet` thickens the BACK by 4 / 2.5 mm x `EAR_MARGIN` x the dog's own scale; the gate `thinnestAt80mm` reads outside a 2 mm rim band; the head near the ears is fitted to the skull under them, the face is not moved), prints the gates as one JSON line and saves `<Breed>_r1` (draw it with `reference/photo_sheet.py --show "<Breed>_r1"`). `add_detail` takes `keep_out` (points, near, far) zones it fades the detail away from (the ears; R2's cuts). Ear type per breed (`EAR_TYPE`): `bat` (French Bulldog) or `drop` (Labrador, D-EAR-5: `retopo_drop_ear.py`); a two-run target (`k9_head_from`, `reference/mv_head_target.py`) gets its body neck eased in to the head's. Gates: crossings per piece incl. `head` (the body's own are reported, not gated). Never writes `breeds/`. `--cams <photo_sheet .json>` (a breed run twice: r1, ps, r1 again) places the eye patch on the photo's eye (D-HEAD-EARS eye round). |
| `retopo_drop_ear.py` | D-EAR-5: a drop ear read off the target's side depth (rays from each side: free flap, skull fill, ear mask) and its front sheet as a grid (`find`, `front_grid`; the read outline is grown by `LEN_X` 1.15 down and `WID_X` 1.5 outward, as Hunyuan's flap is shorter and narrower than the photo's ear); `retopo_head.build_drop_ear` adds the thin back. Blender side; the rules are in `retopo_v2.py`. |
| `socket_ear.py` | D-HEAD-EARS: a breed head with the base's ear socket (12-vertex ring in D-SOCKET-1 order, `order_ring`) and a catalogue ear seated on it (`seat_ear`: `parts_v2.build_part` scaled by photo ear length, root ring = the head's ring; `mirror_ear`; `photo_similarity` for the side photo's landmarks). Pure numpy; `python socket_ear.py` selftest. Used by `retopo_head.py` for `EAR_TYPE` `socket` (beagle, boxer, border-collie; an upright part is scaled by its reach from the ring top either way); `retopo_face.py` follows. R2/R3 do not yet pass on the beagle (see the DECISIONS row). |
| `retopo_v2.py` | Pure numpy rules for `retopo_head.py` (box grid, blocks, inset loops, rim pairing, ear grid, bat-ear grid and its placing, the ear's conch (`ear_cup`), grid fill/fit/smooth, sheet normals, membrane fill, blend weight, ear thickness, symmetrize, watertight checks; the mirror-constrained similarity, the drop-ear mask and frame, the neck ease). `python retopo_v2.py` runs its self-test. |
| `retopo_face.py` | **Plan step R2 (D-FACE-R2): eyes and mouth cut into the R1 head.** First `B <r1.blend> --python reference/photo_sheet.py -- "<Breed>" <id> <prefix> --show "<Breed>_r1"` (its `<prefix>.json` now carries each view's solved camera), then `B <r1.blend> --python retopo_face.py -- "<Breed>" --out <r2.blend> --cams <prefix>.json [--no-detail]`. Eyes: the photo's eye landmark triangulated through those cameras, the opening sized from the head-front photo (`face_cut.EYE_OPEN_PX` per breed; the eye carried onto the skin along that camera's view ray; `EYE_GAZE_OUT` per breed), lid loops + socket wall + a separate quad-sphere eyeball (face_v2's, a dark material; photo_sheet draws a shown mesh's materials). Mouth: closed by default (owner, 2026-12-15: a person cuts it); `--mouth` adds the automatic cut (R2b): the lip line is the target's flews' lower edge (ray profiles), the row laid just under and behind it onto the flews' bottom (R2c), the rows round it following, lips sealed (the lower one in behind the upper's edge, inside the target's jaw), a closed cavity kept off the skin, a tongue shell. The Multires detail is kept off the cut's own faces and a 3.5 mm band only. Prints the gates as one JSON line, saves `<Breed>_r2`. No rig (R3). |
| `face_cut.py` | Pure numpy rules for `retopo_face.py` (eye opening mm from photo px, lid angles, the patch inside a rim, edge loops, the band under a loop, the flews' edge on a ray profile, the rows following a moved row, cavity and tongue rings). `python face_cut.py` runs its self-test. |
| `muzzle_loops.py` | **Plan step R2f (D-MUZZLE-1): nose and mouth loops**, called by `retopo_face.py` after the eye cut. Nose: ring on the photo's pad outline, inner loop, nostril rings, philtrum chain, built in the 4 quads round a midline vertex (nothing outside moves). Mouth: three loops corner to corner along the flews' edge (Labrador: the photo's mouth line), cut by marked edges with a minimum T-join closing the parity (quads only, mirrored). Pure rules + `python muzzle_loops.py` selftest; `fit_new` puts the subdivided surface back on the target. |
| `reference/measure_pad.py` | Thresholds the head-front photos for the nose pad and nostrils (scipy + Pillow) and prints the `PAD` entries `muzzle_loops.py` holds (D-MUZZLE-2). |
| `rig_face_head.py` | **Plan step R3a (D-FACE-R3): the eye and lid bones on a retopo head.** `B <r2.blend> --python rig_face_head.py -- "<Breed>" --out <r3a.blend> [--shots <dir>]` places eye.L/.R at the eyeball centres and the lid bones on the corner line, weights the eyeballs and lid rings (head takes the remainder, corners eased), adds the Armature after the Multires with dual quaternion skinning, and runs face_rig_v2's blink / eye-turn gates on the subdivided dog. **Eye turn and rest pass; the blink does not yet (crossings at the corners, see D-FACE-R3).** No mouth. |
| `lid_geometry.py` | Pure numpy for it: the eyeball's centre and gaze, the corner line (where the two margin planes meet), a lid's direction. `python lid_geometry.py` runs the selftest. |
| `lid_sheet.py` | Tiles `rig_face_head.py --shots` into the R3a sheet (open, half, closed, eye out, eye in per dog): `python lid_sheet.py <dir> <out.jpg> <tag>...` (Pillow). |
| `package_r_dog.py` | **D-PKG-R: a retopo r3 dog as an app package.** `B <r3.blend> --python package_r_dog.py -- "<Breed>" --out <export dir>` gives `<Breed>_r2` the body weights, the 32 fit keys, the tail and blaze regions and the coat from the make_dog_v2 body in the same file, then exports it through `k9_panel.export_dogs`; package with `npm run package:breed -- <export>/<folder> --id <id> --root <test root>`. Test root only. Pose rows fail on the ears' separate shells (see the row). |
| `mouth_from_cut.py` | **D-MOUTH-1, the short path: the owner's mouth cut made a working mouth** (`research/mouth-part-contract.md`). `B <cut.blend> --python mouth_from_cut.py -- "<Breed>" --out <mouth.blend> [--shots <dir>] [--tag <t>] [--skip-face-gates]`. Finds the ONE hole in `<Breed>_r2` (errors on 0 or 2+, or if not mirror-symmetric), grows two lip-roll loops and a closed cavity (palate, floor, throat cap) from its border in the hole's own frame (`face_cut.cavity_rings`' rule), adds a separate `tongue` object, paints `mouth.lip.upper/lower` and `mouth.cavity.palate/floor`, places the jaw bone on the corner line and the tongue bones, weights the jaw by face_rig_v2's rules (`jaw_reach`, `THROAT`, the tongue blend), paints `Col` (dark lips, gum, tongue pink), and prints one `MOUTH` json line of gates (all quads, watertight, symmetry 0, no new skin crossings at rest and jaw open 25 deg, tongue not through the skin, blink / eye-turn numbers unchanged); exit 1 if one fails. Traps in its docstring. Pure rules in `mouth_geometry.py` (numpy, `python mouth_geometry.py` selftest). `sim_mouth_cut.py` stands in for the owner's cut (a band of faces along the lip line, per-breed `LENS`); `mouth_sheet.py` tiles the shots (Pillow). First run 2026-12-16 on a simulated cut: Labrador passes; French Bulldog fails the jaw-open gate (22 new crossings at the cheek beside the corners). |
| `placeholder/` | **The draft Labrador: a low-poly, all-quad cage with a live Subdivision modifier.** `dogs.blend` is the source of truth; a person edits the cage in it (see below). `make_labrador_cage.py` only SEEDS the cage when the file has none (`--seed`; `--force` rebuilds and loses hand edits), renders it (`--renders`), wraps it once onto a reference surface (`--shrinkwrap ref.glb`) and re-checks the exported GLB (`--verify`); the commands and how the cage is built are at the top of the script. `labrador_anatomy.py` holds the measurements and joint positions; `make_placeholder_labrador.py` is now only the helpers the cage builder and `parts/` share (rig fit, weights, fit morphs, regions, studio, verify). Beside them: `k9_out/labrador/detail.glb` (force-added; `k9_out/` is ignored elsewhere), `labrador.placeholder.json` (what the seed made: fit morph names, joint offsets, regions), `preview.png`, `renders/` (each view smooth and as `_wire`, the cage with its edges). Everything is tagged `k9_placeholder`: a draft, nobody approved it. |
| `base_v2/` | **Base mesh v2** (D-BASE-2, D-SOCKET-1; `research/base-mesh-v2-plan.md`): the script-built modular base that replaces the Labrador master at the pipeline switch. `python blender/base_v2/cage_v2.py` (numpy selftest), then `B --python blender/base_v2/make_base_v2.py -- --renders` and `python blender/base_v2/review_sheet.py`. See its README (sockets, quad budget, the Multires-and-keys rule). |
| `make_breed.py` | **A new breed from the master cage.** `blender -b --factory-startup --python make_breed.py -- "French Bulldog"` copies the Labrador cage (same topology and vertex order for every breed), warps cage and joints so its landmarks meet those of `reference/french-bulldog_hunyuan.glb` (`breed_landmarks.py`), wraps the body on (not onto the reference's ears and tail: those are parts), rebuilds the 15 fit sliders, adds the detail layer (below), saves the breed into `placeholder/dogs.blend` (reference kept in a hidden `Reference <Breed>` collection), exports, writes `k9_out/<id>/breed.json` (the breed's default ear and tail parts), packages `breeds/<id>/` as "<Breed> (draft)" and writes reference / cage / final pictures (side, three-quarter, head) to `reference/compare/<id>/`. It refuses a breed that is already in the file (hand edits) unless `--force`. Where the wrap, the detail or a slider would make the surface pass through itself, the warped Labrador shape is kept there (`wrapHeldBack` and `detail.heldBack` in its JSON line say how much). It refuses to package a breed whose surface crosses itself at rest or at a slider's end. Per-breed tweaks are four tables at the top of the script: `COAT` (detail smoothing), `TAIL_OVER_BACK` (tail curled on the croup), `HEAD_UNREADABLE` (head under coat or turned: keeps the master's head, placed and sized), `DEFAULT_PARTS`. `k9 package` refuses a rebuilt breed under its old id when its triangles changed (the export splits each quad on its shorter diagonal, so a new shape is often a new topology hash): see `breeds/README.md`. Traps are at the top of the script. Faults per breed: `breeds/README.md`. Not done: per-breed joint offsets for the sliders are not written anywhere (the Labrador's in `labrador.placeholder.json` are the seed's, from before it was fitted to its reference). Since D-MODEL-1 `make_dog.py` shapes the breed's mesh after it (the cage it makes is the starting point, not the dog). |
| `breed_landmarks.py` | **Where a standing dog's landmarks are, and the warp between two dogs.** Plain numpy, no Blender (`python breed_landmarks.py` runs its self-check). Finds nose, stop, skull, nape, throat, forechest, jaw, back, belly, rump, tail, the trunk's and head's half widths and each leg's lines from a surface and its middle-plane outline; builds the thin-plate warp that carries the master's landmarks onto a reference's; says which reference points are tail or ear. What it cannot find (eyes, ear roots, single joints) and its traps are at the top of the file. |
| `poses/` | **The body poses.** `pose_table.py` is the table (bone turns in degrees, names, what rests on the floor); `make_poses.py` poses the live breed, measures the contact, renders, and writes `catalogue/poses/`. See `poses/README.md`. |
| `candidates/` | The two versions built from the same brief (`candidates/BRIEF.md`) so the owner can choose: `fable/` (adopted, 50 bones) and `astra/` (48 bones). See `candidates/COMPARISON.md`. |

Self-test: `"C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python blender/k9_panel.py -- --selftest`

## Editing a dog

Every dog is one collection with two objects (`MANUAL-EXPORT.md` has the table): `<Breed>_body` is **the
dog**, a 1,918-quad mesh with Multires (2 levels) then Armature, exported as its detailed surface;
`<Breed>_rig` is the skeleton. The generated reference sits in the hidden collection `Reference <Breed>` as
`<Breed>_target` (never exported; `make_dog.py` shapes the dog onto it).

1. Open `placeholder/dogs.blend`. Select `<Breed>_body`, Tab into Edit Mode and move its vertices (the
   Multires detail rides on them). X mirror is on. Trap: the shaped dog is not mirror-symmetric (it is a
   generated dog), so a mirrored edit moves two sides that differ a little.
2. Shape only. Adding or removing a loop changes the topology: every breed shares the master's layout, and
   the app's own-part cut and the fit keys read it. For finer form, sculpt the Multires level.
3. Weights, marking regions and the own-ear and own-tail tags are vertex groups of `<Breed>_body`.
4. Press **Check**, then **Export** in the K9 panel (choose the dog in its dropdown); or
   `npm run export:dog -- "French Bulldog"` from a shell (it reads the file as last saved).
   Export writes the detailed surface with its weights and every fit shape key (15 sliders, a `.min` and a
   `.max` each). Nothing in the file is changed.
5. Package (`breeds/README.md`), or `npm run export:dog -- "French Bulldog" --replace` for both steps.

**Units: millimetres** (DECISIONS D-UNITS-1). dogs.blend's scene unit scale is 0.001, so 1 Blender unit is
1 mm and each dog is at true size. A plain glTF export is in mm; `npm run package:breed` detects that
(rest height over 10) and scales it to metres (`tools/k9/glbUnits.ts`). Every threshold in `make_dog.py` is in mm. Debt: `placeholder/make_labrador_cage.py --seed` and `parts/make_parts.py` still write a metre file (run `to_mm.py` after them).

### Ears may sink into the head, thickness minimums apply

DECISIONS D-EAR-1. An ear (and the tail root) may pass into the head, neck or body; the export unions the
solid. But at an 80 mm print the ear is at least 2.5 mm thick across the flap and 4 mm at the root (an
edited ear must keep a loop round its edge and rounded rims). `make_dog.py` reports `earFlap`, `earRoot`
and `partIntoBody`, and fails a dog below the minimums or with any other self-crossing.

### Why no Mirror modifier

Each dog is one full, exactly symmetric mesh; edit it with X-mirror and Topology Mirror on (saved on in
dogs.blend, with Sculpt X symmetry). A half mesh with a Mirror modifier does not work here:
- Blender forces Multires to the top of the modifier stack (tested: it moves itself above a Mirror), so the
  half mesh would subdivide with an open centre edge and leave a seam ridge down the spine and face.
- Applying a geometry modifier at export clashes with the 30 fit shape keys.

## The dog mesh

D-SURFACE-1 (the generated surface bound to the cage by Surface Deform) was dropped the same day: 13 MB a
breed, a 320 MB `dogs.blend`, broken by any cage edit and not editable by a person. D-MODEL-1 keeps one mesh:

- **The master's layout, shaped per breed.** 1,918 quads x 16 is 61,376 exported triangles on every breed.
- **The photos are the truth for the head.** `make_dog.py`'s `EYES` holds each breed's eye place, measured on
  its `side.png` and `head-front.png` (the measures are in the comment beside each entry).
  `photo_fit.py` (numpy only, `python blender/photo_fit.py` = selftest) fits the base mesh to ALL photo views: a scaled-orthographic
  camera per view solved from `landmarks.json`, outline vertices pushed to the photo mask's edge, landmark vertices pulled, moves
  averaged, smoothed and kept L/R symmetric; make_dog runs it when the breed has `masks.npz` (report `photoFit`). Judge: `reference/photo_sheet.py`.
  `reference/silhouette_iou.py` scores the export against the photos (side, front, top, head-front);
  the French Bulldog's head-front.png is a full-body FRONT view, judged as one (its own camera and landmarks): the owner's major ear and face reference;
  `BAD_PHOTOS` there lists the photos that show something else, with the reason, and they are never scored.
- **Ears and tail.** astra-review's ears and tail (`placeholder/cage_parts.json`, laid by a similarity on the
  root ring) where a breed has one; `PART_SOURCE` makes a breed use the target's own ear instead (the
  Labrador: the template's stood off the head like a board). A kept ear or tail is thickened to print.
  `EAR_FROM_PHOTOS` breeds (French Bulldog) get upright ears BUILT from the front photos (D-EAR-2,
  `ear_shape.py`, numpy only, `python blender/ear_shape.py` = selftest): five parallel rings, width and splay
  from the photo outline between `ear_tip`, `ear_root_front` and `ear_root_outer` (landmarks.json), depth and
  cup from the target's ear, the template's slot order kept, the right ear the left one's mirror.
- **Fit keys are tamed, not remade.** Where a key's end would make the dog cross itself, its move is halved
  there; the JSON line's `keysTamed` says which keys and what share of the mesh, so a weak slider is known.
- **No crossings.** Counted on both diagonals of every quad, at rest and at each slider end.

Traps:
- Never remove a Multires with `modifiers.remove()` in a script; the detail stays in the mesh and the
  next Multires wears it. `make_labrador_cage.swap_smoothing` uses the operator, which deletes it.
- A build replaces the dog: run it with `--force` only on a breed with no hand edits you want to keep.

Marking regions: vertex groups `region.mark.*` (chest, blaze, muzzle, eyebrow.L/.R, sock.front.L/.R,
sock.hind.L/.R, belly, saddle, tail-tip). `make_labrador_cage.py -- --marks` draws them on the Labrador's cage and copies
them, vertex for vertex, to every breed (one layout). Repaint them on `<Breed>_body` in Weight Paint if a mark sits wrong.
Export writes each as the vertex attribute `_REGION_MARK_<NAME>` (float 0..1) of `detail.glb`, and the own-part tags as
`_REGION_EAR_OWN_L`, `_REGION_EAR_OWN_R`, `_REGION_TAIL_OWN`. `preview.glb` carries none of them (gltfpack drops custom attributes).

Traps (the cage):
- The exported surface should not pass through itself, at rest or at the end of any fit slider (the app has to
  rebuild a dog that does, which takes seconds per export). `make_dog.py` counts both and tames the keys.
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
