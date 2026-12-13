# blender/

Blender-side tools for the dog file (D-BLEND-1). Blender 5.2 LTS.

| File | What it is |
| --- | --- |
| `k9_panel.py` | **The K9 panel.** One plain-text file: open it in any text editor, copy all, paste into Blender's Text Editor, press Run. Adds the K9 tab (N sidebar): Create master rig, New dog from master, Check, Sync from master, Export selected / all. Re-run reloads it; restarting Blender removes it. Also runs headless (`--check`, `--export`, `--export-all`, `--selftest`); usage is at the top of the file. |
| `placeholder/` | **A scripted draft Labrador, not the owner's sculpt.** `labrador_anatomy.py` holds the measurements and the pure geometry (cross-section lofts, detail forms, brush-like sculpt at landmarks, joint positions; numpy only, `python labrador_anatomy.py` self-checks). `make_placeholder_labrador.py` is the Blender side: voxel remesh to one solid, the dog's rig fitted to its joints, automatic weights, fit morphs (`fit.build`, `fit.leg-length`, `fit.muzzle-length`, `fit.body-length`, each `.min`/`.max`), `region.*` vertex groups (with `region.ear-own.L/R` and `region.tail-own`, D-PARTS-1), all through the panel's own create-master, new-dog, Check and Export. Outputs beside it: `dogs.blend`, `k9_out/labrador/detail.glb` (force-added; `k9_out/` is ignored elsewhere), `labrador.placeholder.json` (fit morph names, joint offsets, regions, Check result), `preview.png`, `renders/` (side, front, three-quarter, top, head, jaw open, each fit morph at full). Everything is tagged `k9_placeholder`. Build, `--shape` (look only) and `--verify` commands are at the top of the script; the known rough edges are at the top of the anatomy file. Delete the folder when the real Labrador lands. |
| `candidates/` | The two versions built from the same brief (`candidates/BRIEF.md`) so the owner can choose: `fable/` (adopted, 50 bones) and `astra/` (48 bones). See `candidates/COMPARISON.md`. |

Self-test: `"C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python blender/k9_panel.py -- --selftest`
