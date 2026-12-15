# blender/reference/ - Hunyuan3D reference meshes

Realistic dog meshes made with Tencent Hunyuan3D (decision 2026-12-14). **Since DECISIONS D-MODEL-1 each one is the shape its breed's mesh is fitted to**: `blender/make_dog.py` draws the master's 1,918-quad layout onto it (the body) and lays a Multires detail from it; the head is then corrected to the breed's photos in `images/<id>/`. The mesh itself is never exported. They are single-image reconstructions, not sculpts; expect a soft surface, a guessed far side and noisy coat detail. Read the licence section below before anything built from them is shown outside Taiwan.

| Path | What |
|---|---|
| `<breed-id>_hunyuan.glb` (Labrador from Hunyuan3D-2.1, the other 21 from 2.0) | Cleaned reference per breed: nose to -Y, Z up, paws at Z=0, centred on X/Y, scaled so the **withers** (top of the shoulder blades, not the head) are at the breed's real height (table below). Largest shell only, holes filled, watertight, <= 300k triangles. |
| `images/<breed-id>/` | **Every reference photo of a breed, in one folder.** `side.png` is the Hunyuan input: "generated with OpenAI image generation via Codex CLI" (true side profile, grey studio background). |
| `raw/` | The untouched Hunyuan output of every generation plus a raw render of each and `INDEX.md` (model, seed, resolution, time, triangles, verdict). |
| `renders/<breed-id>_{side,front,back,top,three_quarter,head}.png` | Renders of the cleaned mesh (Blender Workbench, orthographic). |
| `render_raw_vs_result.py` | **The picture gate.** Renders each raw reference beside the exported `k9_out/<id>/detail.glb` through one camera in one grey (three-quarter and head) and joins them into `raw_vs_result.jpg`; usage in its header. A breed passes when a person reads the two as the same dog. `raw_vs_fit.jpg` is the sheet that showed the cage-fitted dogs did not; `posed_sit_lie.jpg` is four breeds exported sitting and lying. |
| `clean_reference.py` | Blender 5.2 headless cleanup + renders (usage in its header). |
| `run_breed.py` | One breed end to end (generate, copy raw, clean, add INDEX row); `make_index.py` builds `raw/INDEX.md` from `verdicts.json`. |
| `align_head.py` | The HEAD AND EAR target: a Hunyuan3D run on a breed's close-up photo, laid on the body target (whole-dog ICP, head sized by spread, ear roots on the rig's ear bones), saved as `<id>_head_hunyuan.glb` (mm, decimated to 80k faces, ~1 MB). French Bulldog: from `head-front.png` (raw renders: open eyes, stop, nose pad, bat ears; the `head-34` run is a bust with hair noise on the crown). |
| `french-bulldog_front_hunyuan.glb` | Hunyuan 2.0 on `head-front.png` (a whole dog from the front), cleaned at true withers 0.30 m, 150k tris (3.6 MB). Best face and ears of the single-view runs, but its body is 43 % too short front to back (283 mm against the side run's 494 mm; the side photo agrees with 494): a front photo only guesses depth. So only its HEAD is used, through `align_head.py`, stretched front to back between the ear roots and the side run's nose. |
| `set_target.py` | Makes a cleaned reference a breed's `<Breed>_target` in a build file: after `make_breed.py --reference` (metres), swaps the body's Multires for a Subdivision, converts to mm (`to_mm.py`), imports the target and tags ear-own (above the crown) and tail-own. |
| `french-bulldog_mv_hunyuan.glb` | **The French Bulldog's target (2026-12-14):** Hunyuan3D-2mv on front.png + side.png (as "left") + rear.png (`S:\ai\hunyuan3d\run_mv.cmd`), cleaned at withers 0.30 m, 150k tris. Its length (415 mm against 365 mm to the ear tips) matches the side photo; the face, stop, bat ears and screw tail read as the photos. It replaced the side run, the front-photo run and the spliced head target (`align_head.py`, kept for breeds without a good mv run). |
| `<breed-id>_mv_hunyuan.glb` (14 breeds: beagle, border-collie, boxer, chihuahua, cocker-spaniel, corgi, dachshund, german-shepherd, golden-retriever, labrador, pomeranian, pug, shih-tzu, toy-poodle) | Cleaned multi-view runs (2026-12-15): Hunyuan3D-2mv on `images/<id>/front.png` + `side.png` (as "left") + `rear.png`, seed 1234, octree 380, 50 steps; raws `raw/hy2mv-<id>-seed1234.glb`. Cleaned like the single-view meshes (largest shell, holes filled, Z=0, withers from the table below, 300k tris, watertight) but with `clean_reference.py --rot 0,0,0`: the mv GLBs carry the length on the glTF Z axis, not X, so the default `0,0,90` would lay them sideways. Same nose-to-Y- frame as the side-run meshes. They run 6-29 % shorter nose to tail than the side runs; every front view is a symmetric face. Nothing is picked: the side-by-side sheets are in `.tmp/dogbuild/mv-compare/` (not in git). |
| Multi-view choice per breed | Raw mv runs compared by eye with the side runs (2026-12-14): **french-bulldog mv**, **pug mv** (curled tail, wrinkles, front), **german-shepherd mv** (erect ears, full brush); **labrador side** (a tie; the draft is built on it), **dachshund side** (clearer long ears), **pomeranian side** (the mv coat is spiky noise, worse to print). Only the French Bulldog's mv target was cleaned and committed at that point; the other 14 were cleaned on 2026-12-15 (next row), nothing picked. |
| `photo_masks.py` | Per breed, the dog's outline in each photo (GrabCut, `silhouette_iou.photo_mask`) saved bit-packed as `images/<id>/masks.npz` (~10 kB) for the photo fit; `--sheet` draws masks and `landmarks.json` points to review. |
| `mv_head_target.py` | D-EAR-5: a breed's target from two runs: `B <fitted.blend> --python mv_head_target.py -- "<Breed>" <mv.glb> --out <file.blend> [--neck 396]` lays the mv run's head on the side target's (mirror-constrained similarity on the head ahead of the neck ring) and makes `<Breed>_target` = mv faces ahead of the plane + side faces behind (`k9_head_from` set; the side one kept as `<Breed>_side_target`). Labrador: neck 372. |
| `photo_sheet.py` | The judge: one row per photo view: the photo, the raw target and the built dog from that photo's solved camera (and the base wire for head views), IoU and landmark error (mm); two sheets (`_1`, `_2`) and a third (`_3`) of head close-ups (front, head-front, head-34: the same four cells cut to the photo's head); BAD_PHOTOS listed as skipped. Give the render step an ABSOLUTE out-prefix (a relative one lands on C:). `--show "<object>"` draws another mesh (an R1 head on the cut body) at the same cameras, with a wire for every row; `--compose ... --views a,b` writes ONE sheet of those rows and their close-ups; add `--ears` for ONE sheet of close-ups only, cut round the ears and eyes of every asked view (side and rear-34 too). |
| `images/<id>/landmarks.json` | Photo landmarks placed by eye on a 64 px grid (nose, eyes, ear tips and roots, stop, chin, withers, tail root/tip, four paws; L/R = the dog's sides). Front views also carry `ear_root_outer` (where the ear's outer edge meets the head), which `make_dog.shape_ears` cuts the ear outline at (D-EAR-2). |
| `PROGRESS.md` | Per-breed progress log. |

## How it was made

- **Model:** Hunyuan3D-2.0 shape DiT (`hunyuan3d-dit-v2-0`, fp16) + its VAE, from the official repo `github.com/Tencent-Hunyuan/Hunyuan3D-2` (commit `f8db63096c8282cb27354314d896feba5ba6ff8a`, 2025-10-28) and weights `tencent/Hunyuan3D-2`. Shape only; no texture pipeline, no custom rasterizer.
- **Why 2.0 and not 2.1:** 2.1 (`Hunyuan3D-2.1`, commit `82920d643c0dc2f7bfd7255f45f62d386edfe60c`) is also installed and runs, but its shape model needs about 10 GB VRAM; with another process holding 12+ GB of the 3090 it spilled into system memory and ran about 20 s per step (about 30 min per mesh) instead of about 1 s. See the Labrador comparison note at the end. 2.5 and 3.0 have no open weights (the `tencent` HF org lists only 1, 2, 2mini, 2mv, 2.1, Omni, Part).
- **Settings:** 50 steps, guidance 5, octree resolution 384 (Labrador at 512), seed 1234, background removed by `rembg` (default model) before generation. About 59 s and 5.7 GiB VRAM peak at 384; 480 s and 6.6 GiB at 512 (slow only because the GPU was shared).
- **Install:** `S:\ai\hunyuan3d\` (own venv, Python 3.11, torch 2.6 cu124, transformers 4.46, diffusers 0.31). `HF_HOME` and rembg models live there too, nothing on C:. Rerun one image: `S:\ai\hunyuan3d\run_shape.cmd <image.png> <out.glb> --seed 1234 --octree 384`; a whole breed: `python run_breed.py <breed-id>`.
- **Cleanup** (`clean_reference.py`): rotate 90 deg about Z (Hunyuan puts the dog's length along X), keep the largest shell, fill holes, drop to Z=0, scale so the highest vertex between 30 % and 42 % of the length from the nose equals the withers height, decimate to 300k triangles if above, check manifold.
- **Image prompt:** see `images/breeds.txt` and `images/gen.sh` (the Codex agent's prompts). The owner's Gemini key is free-tier and every Gemini image model answered HTTP 429 "free_tier_requests, limit: 0", so Gemini was not used.

## Withers heights used

Adult male, mid-range of the breed standard (FCI standard unless noted; AKC where the FCI gives no figure). The owner may overrule any value; edit `WITHERS` in `run_breed.py` and rerun.

| Breed | Withers (cm) | Source |
|---|---|---|
| Labrador | 57 | FCI 122: males 56-57 |
| Golden Retriever | 58 | FCI 111: males 56-61 |
| German Shepherd | 63 | FCI 166: males 60-65 |
| French Bulldog | 30 | AKC/FCI 101: about 27-35 |
| Pug | 30 | AKC: 10-13 in (25-33) |
| Dachshund (standard) | 22 | FCI 148 sets chest girth, not height; AKC/KC practice about 20-27 |
| Chihuahua | 20 | AKC/KC: 15-23 |
| Toy Poodle | 27 | FCI 172: up to 28 |
| Pomeranian | 21 | FCI 97: 18-22 |
| Shih Tzu | 26 | FCI 208: up to 26.7 |
| Beagle | 38 | FCI 161: 33-40 |
| Pembroke Corgi | 28 | FCI 39: 25-30 |
| Border Collie | 53 | FCI 297: males about 53 |
| Cocker Spaniel (English) | 39 | FCI 5: males 39-41 |
| Boxer | 60 | FCI 144: males 57-63 |
| Great Dane | 80 | FCI 235: males at least 80 |
| Yorkshire Terrier | 22 | AKC/KC practice: 18-23 |
| Miniature Schnauzer | 35 | FCI 183: 30-35 |
| Shiba Inu | 39.5 | FCI 257: males 39.5 |
| Bernese Mountain Dog | 66 | FCI 45: males 64-70 |
| Maltese | 23 | FCI 65: males 21-25 |
| Greyhound | 72 | FCI 158: males 71-76 |

These figures are recalled from the standards, not re-fetched during the run; check any value that matters before using it as a measurement.

## Mesh stats

All 22 cleaned meshes: 300,000 triangles (decimated from 350k-630k), one shell, 0 boundary and 0 non-manifold edges (watertight), about 7.2 MB each, withers at the table height, paws at Z=0, nose toward -Y. Per-generation numbers are in `raw/INDEX.md`. No breed failed; Yorkshire Terrier is the weakest (see its verdict).

## Known problems (all meshes)

- Single side image: the far side, chest width and top view are guesses; bodies tend to be a little narrow and the tail sometimes curves sideways in the top view.
- Coat texture (Golden, Pomeranian, Yorkshire and similar) becomes lumpy geometry; use the silhouette, not the fur.
- Legs: the two legs of a pair can sit very close or touch at the paws; see each breed's verdict in `raw/INDEX.md`.
- Bounding-box and withers values assume the dog stands square; a head held very high does not move the withers because the measurement window ignores it.

## Licence - Tencent Hunyuan 3D 2.0 Community License

`S:\ai\hunyuan3d\LICENSE` (copied from the repo; same text is in `repo21/LICENSE` for 2.1) governs the model and its output. Territory clause, exactly as written in the LICENSE file:

> “Territory” shall mean the worldwide territory, excluding the territory of the European Union, United Kingdom and South Korea.

and section 5(c): "You must not use, reproduce, modify, distribute, or display the Tencent Hunyuan 3D 2.0 Works, Output or results of the Tencent Hunyuan 3D 2.0 Works outside the Territory. Any such use outside the Territory is unlicensed and unauthorized under this Agreement." Section 5(b) also forbids using the Output "to improve any other AI model". Practical effect for mixo-k9: these meshes and anything shown or distributed from them must not be used in the EU, UK or South Korea; reference-only use in Taiwan is inside the Territory. **Since D-MODEL-1 the shipped dogs are our own mesh, but shaped onto these meshes and carrying their detail** (Multires): treat every breed package and every file a user exports as possibly Output under this licence. Settle the licence with a lawyer before a public launch, or the app must not be offered in the EU, the UK or South Korea.

## Hunyuan3D-2.0 vs 2.1 (Labrador, same image, seed 1234, octree 384)

Renders side by side: `raw/hy2.0-labrador-seed1234-oct512_*.png` (2.0, octree 512) and `raw/hy2.1-labrador-seed1234_*.png` (2.1). **2.1 is better**: the chest is deeper and wider (the 2.0 chest is narrow in the front view), the head and neck folds are better modelled, legs and otter tail are equally good. So `labrador_hunyuan.glb` is the 2.1 result. The other 21 breeds stay on 2.0 because 2.1 took 1235 s (peak 7.7 GiB allocated) while another process held 12-16 GB of the 3090 and the card spilled into system memory; 2.0 needs 5.7 GiB and took about 59 s. On a free GPU 2.1 ran at about 3 s per step in its first steps (not measured to the end). To redo any breed with 2.1 when the GPU is free: `python run_breed.py <breed-id> --model 2.1` (writes `raw/hy2.1-...` and overwrites `<breed-id>_hunyuan.glb`; check `nvidia-smi` and the lock file `.tmp/gpu.lock` first). 2.1 loads a pickled `.ckpt` from the official `tencent/Hunyuan3D-2.1` repo, so only run it from that repo.

## Reference photos, one folder per breed

`images/<id>/` holds every photo of that breed, all of the SAME dog:

| File | Sculpting purpose |
|---|---|
| `side.png` | body proportions, silhouette (the Hunyuan input; in git) |
| `front.png` | chest width, stance, facial proportions |
| `rear.png` | pelvis, hind legs, tail attachment |
| `top.png` | skull width, rib cage, waist |
| `front-34.png` | facial depth, muzzle, shoulders |
| `rear-34.png` | haunches and musculature |
| `head-front.png` | eyes, nose, mouth, ears |
| `head-34.png` | facial anatomy and expression |

`images/gen.sh` makes `side.png` (Codex image generation, prompts in `images/breeds.txt`);
`images/gen_views.sh` makes the other seven from it (`-i side.png`, so it is the same dog). Both skip files that
exist; `gen_views.sh` waits out Codex usage limits. Progress: `images/progress-side.txt`,
`images/progress-views.txt`. Only `side.png` is in git; the other views are 16 MB a breed, kept on disk.
Known faults: a view can come out at another angle or with the tail misplaced (the Labrador's front view has
its tail between the front legs): look at a breed's views before trusting them.
