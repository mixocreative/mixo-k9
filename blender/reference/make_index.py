"""Build raw/INDEX.md from raw/INDEX.rows (written by run_breed.py) and verdicts.json (written by whoever Read the renders).
Last row per file wins. Run after each batch: python make_index.py"""
import json, os
H = os.path.dirname(os.path.abspath(__file__))
v = json.load(open(f"{H}/verdicts.json", encoding="utf-8")) if os.path.exists(f"{H}/verdicts.json") else {}
rows = {}
for line in open(f"{H}/raw/INDEX.rows", encoding="utf-8"):
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    rows[cells[0]] = cells
out = ["# Raw Hunyuan3D outputs", "",
       "Every file here is the **unmodified** Hunyuan3D output (trimesh GLB, Hunyuan's own frame and scale). Renders `<file minus .glb>_<view>.png` "
       "use the same transform as the cleaned meshes (rotate, drop to Z=0, scale) and the same cameras as `../renders/`, but no cleanup: "
       "what you see is what the model made. Cleaned results are `../<breed>_hunyuan.glb`.", "",
       "Size rule: the raw GLBs total well over 150 MB, so only the two Labrador raw GLBs (2.0 and 2.1, the comparison) are committed; the rest stay on disk at "
       "`S:\\ai\\k9\\blender\\reference\\raw\\`. Every render is committed.", "",
       "| file | model | image | seed | resolution (octree) | time | triangles | glb size | verdict |", "|---|---|---|---|---|---|---|---|---|"]
for f, c in rows.items():
    c[-1] = v.get(f, c[-1])
    out.append("| " + " | ".join(c) + " |")
open(f"{H}/raw/INDEX.md", "w", encoding="utf-8").write("\n".join(out) + "\n")
