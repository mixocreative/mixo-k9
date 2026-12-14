# Prompt for Codex (Astra): build the dogs, second version

How to run it: open PowerShell, then

```powershell
cd S:\ai\k9
codex -m gpt-6-astra
```

and paste everything below the line. Let it run; answer only if it asks.

---

Build realistic, human-editable 3D dogs for mixo-k9 (`S:\ai\k9`), a browser editor where dog owners recreate
their own dog and 3D-print it. Another builder (Fable) is building its own version in the same project at the
same time; the owner will compare the two and choose. Read `START-HERE.md` and `blender/README.md` first.

## Where you work: rules
- Work in `S:\ai\k9`. Put EVERYTHING you make in `blender/candidates/astra/dogs/`.
- Never create a folder anywhere else, inside or outside the project.
- Do NOT edit or save:
  - `blender/placeholder/dogs.blend` (Fable's and the owner's), `blender/k9_panel.py`, `src/`, `breeds/`,
    `catalogue/`, `tools/`;
  - anything in `blender/reference/` or `assets/` (read only).
- If the panel or the packager refuses your dog, write down why; do not change them.
- Git: commit ONLY your own files, by explicit path: `git commit -- blender/candidates/astra/dogs/<files>`.
  - Never `git add -A`, `git add .`, a bare `git commit` or `git stash`: Fable's uncommitted work is in the
    same tree.
  - Do not push, merge or deploy. No GitHub Actions.
- GPU: one heavy CUDA job at a time on this PC. Render with EEVEE. If you must use CUDA, create
  `S:\ai\k9\.tmp\gpu.lock` while it runs, and wait while it exists.
- Blender 5.2 is `C:\Program Files\Blender Foundation\Blender 5.2\blender.exe`; run it headless
  (`-b --factory-startup --python script.py -- args`).

## Breeds: start with 6
Labrador, French Bulldog, Dachshund, Pug, German Shepherd, Pomeranian (ids `labrador`, `french-bulldog`,
`dachshund`, `pug`, `german-shepherd`, `pomeranian`). Do the other 16 (the ids in
`blender/reference/images/breeds.txt`) only after the owner has seen these.

## References (read only)
- `blender/reference/images/<id>/`: every photo of the breed, 8 views of ONE dog, for sculpting.
  - `side.png`: body proportions, silhouette.
  - `front.png`: chest width, stance, facial proportions.
  - `rear.png`: pelvis, hind legs, tail attachment.
  - `top.png`: skull width, rib cage, waist.
  - `front-34.png`: facial depth, muzzle, shoulders.
  - `rear-34.png`: haunches and musculature.
  - `head-front.png`: eyes, nose, mouth, ears.
  - `head-34.png`: facial anatomy and expression.
  - These are still being generated; `blender/reference/images/progress-views.txt` says which exist. Use what exists, and look again
    before each breed.
- `blender/reference/<id>_hunyuan.glb`: the breed as a cleaned, watertight 300k-triangle mesh, made by
  Hunyuan3D from `side.png`. This is the high-poly target.
- `assets/hunyuan-2026-12-14/raw/`: the untouched Hunyuan outputs and their renders.
- Rejected before, do not repeat:
  1. One shared Labrador mesh bent into each breed: every breed came out as the same smooth Labrador
     puppy.
  2. A low-poly cage used as a handle, with the high-poly surface bound to it. The owner: "THE DOG MODEL needs
     human edit."
- Your earlier run, `astra-review/` (read it: README and `astra_vs_raw.jpg`), got half of it right. The
  owner says its cage looks IDEAL for editing: the master's clean anatomical loop layout, reshaped per breed
  (ears, tail, muzzle, body). KEEP that approach. Its fault is the HEAD: every subdivided face is the same pig
  snout with slit eyes, nothing like the reference (the French Bulldog has no folds or jowls; the Pomeranian
  reads as a cat). Fix that with more face loops and Multires. Do not edit or move `astra-review/`.

## What the dog must be (the owner's rules)
1. **The dog model is ONE low-poly, ALL-QUAD mesh per breed**, the clean loop layout of your `astra-review`
   cage reshaped to that breed's Hunyuan mesh and checked against the 8 photos. A person opens it in Blender and
   edits THIS mesh. There is no handle or bound surface.
   - Add loops where the look lives: eyes, brow, muzzle, lips, jowls, nose, ears, paws. About 2,500–5,000
     quads.
   - Clean edge loops round the eyes, mouth and nose, and at least 3 loops round each knee, hock, elbow,
     wrist, shoulder and the neck, so they bend cleanly. Keep poles (vertices without exactly 4 edges) off
     the joints and the face's main lines.
   - Ears and tail are part of the same mesh, in one piece.
   - Mirror-symmetric in X, except where the reference is not.
2. **After Subdivision it looks NEAR IDENTICAL to the Hunyuan high-poly** (ears, face folds, muzzle, stop,
   chest, paws, tail, proportions).
   - Modifiers, in order: Subdivision Surface (Catmull-Clark, level 2), then Armature.
   - Plain Subdivision will not hold face folds and jowls: use Multiresolution (2–3 levels, reshaped onto the
     Hunyuan surface) in its place. The low-poly base stays the editable mesh.
   - Never apply the modifiers: the export bakes the subdivided dog.
3. **True real-world size**, in metres, Unit Scale 1.0: an adult at its breed standard's height at the
   withers. Never normalise the size; the export scales for print.
   - Z up; the dog stands on Z = 0; the NOSE POINTS TO -Y; its left side is +X.
4. **The armature `<Breed>_rig` is exactly the 50-bone rig of the K9 panel.**
   - The names, parents and layout are `BONE_TABLE` in `blender/k9_panel.py`. Make it with the panel's
     functions ("Create master rig", "New dog from master"), headless.
   - Move and scale bones so each joint sits where this breed's joint is.
   - Never rename, add or delete bones, never change parents, never change bone roll.
5. **Skin weights** on the dog mesh: vertex groups named after the deform bones, at most 4 bones per vertex,
   normalised. Joints must bend cleanly in the poses of `blender/poses/pose_table.py` (sit, lie, play-bow).
6. **The 15 fit shape keys** on the dog mesh, each a pair `fit.<id>.min` and `fit.<id>.max`:
   `build, body-length, leg-length, muzzle-length, head-size, skull-width, muzzle-depth, ear-set, neck-length,
   neck-thickness, chest-depth, chest-width, belly-tuck, topline, tail-set`.
   - What each one means: `FIT_IDS` and its builders in `blender/placeholder/make_placeholder_labrador.py` and
     `make_labrador_cage.py`.
   - Each key moves this breed a realistic amount.
7. **Paint regions** as vertex groups with weights 0..1: `region.mark.chest`, `.blaze`, `.muzzle`,
   `.eyebrow.L/.R`, `.sock.front.L/.R`, `.sock.hind.L/.R`, `.belly`, `.saddle`, `.tail-tip`.
8. **Print-ready:** the subdivided dog, at rest AND at every fit slider's min and max, is:
   - closed and manifold: no holes, no open or non-manifold edges;
   - not passing through itself anywhere (test both diagonals of each quad);
   - one piece;
   - at least 1 mm thick at the ear tips, tail and toes when scaled to 80 mm tall;
   - with legs not touching at rest.

## Deliver
- `blender/candidates/astra/dogs/dogs_astra.blend`: one collection per breed, named with its English name
  (`French Bulldog`), holding `<Breed>_body` (the dog mesh) and `<Breed>_rig`. The references are not in it.
- Export with the project's exporter, unchanged:
  ```
  blender -b blender\candidates\astra\dogs\dogs_astra.blend --python blender\k9_panel.py -- --check "French Bulldog"
  blender -b blender\candidates\astra\dogs\dogs_astra.blend --python blender\k9_panel.py -- --export "French Bulldog" --out blender\candidates\astra\dogs\k9_out
  ```
  - `--check` must report no errors.
  - Then package into your own scratch folder, never `breeds/`:
    `npm run package:breed -- blender/candidates/astra/dogs/k9_out/french-bulldog --id french-bulldog --title "French Bulldog (Astra)" --root blender/candidates/astra/dogs/breeds`
- `blender/candidates/astra/dogs/README.md`: how you built each dog, how a person edits it, what is not
  done.

## Checks, per breed
1. **Distance:** measure the distance between the subdivided dog and the Hunyuan surface, both ways, in mm at
   true size. Report the mean, the 95th percentile, the max, and where the max is (ear tip, toe, tail...).
   - Target: a mean well under 1 mm and a 95th percentile of about 1–2 mm on a mid-size dog.
   - Add quads where it misses.
2. **Pictures** (EEVEE, the same camera, grey material and lights for all):
   - Hunyuan | your low-poly mesh as wireframe | your subdivided dog, at three-quarter, side and head
     close-up.
   - Your dog posed sit and lie, with the bone turns of `blender/poses/pose_table.py`.
   - Save them to `blender/candidates/astra/dogs/compare/<id>/`, and one sheet of all breeds,
     `blender/candidates/astra/dogs/astra_vs_raw.jpg`.
   - LOOK at every picture. A breed passes only if, side by side, it looks near identical to its Hunyuan mesh
     and bends cleanly in sit and lie. Iterate until it does.
3. **Print-ready and `--check`**, as above.

## Report at the end
A table per breed:
- passes the picture check (y/n);
- quad count;
- distance (mean, 95th percentile, max and where);
- `--check` result;
- print-ready (manifold; self-crossings at rest and at slider ends; thinnest part);
- sit and lie bend quality;
- faults.

Give the sheet path and your commit ids.
