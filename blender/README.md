# blender/

Blender-side tools for the dog file (D-BLEND-1). Blender 5.2 LTS.

| File | What it is |
| --- | --- |
| `k9_panel.py` | **The K9 panel.** One plain-text file: open it in any text editor, copy all, paste into Blender's Text Editor, press Run. Adds the K9 tab (N sidebar): Create master rig, New dog from master, Check, Sync from master, Export selected / all. Re-run reloads it; restarting Blender removes it. Also runs headless (`--check`, `--export`, `--export-all`, `--selftest`); usage is at the top of the file. |
| `placeholder/` | **Not a real dog.** `make_placeholder_labrador.py` builds a scripted stand-in Labrador (blob body, automatic weights, fit morphs, `region.*` vertex groups) through the panel's own create-master, new-dog, Check and Export, so the pipeline can run before the sculpt exists. Outputs beside it: `dogs.blend`, `k9_out/labrador/detail.glb` (force-added; `k9_out/` is ignored elsewhere), `labrador.placeholder.json` (fit morph names, joint offsets, regions, Check result), `preview.png`. Everything is tagged `k9_placeholder`. Build and `--verify` commands are at the top of the script. Delete the folder when the real Labrador lands. |
| `candidates/` | The two versions built from the same brief (`candidates/BRIEF.md`) so the owner can choose: `fable/` (adopted, 50 bones) and `astra/` (48 bones). See `candidates/COMPARISON.md`. |

Self-test: `"C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python blender/k9_panel.py -- --selftest`
