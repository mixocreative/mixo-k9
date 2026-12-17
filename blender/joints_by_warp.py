"""
JOINTS BY WARP - one job: write a breed's joints file for breed_from_cage.py by carrying a hand-read one (the Beagle's)
onto the breed's raw multiview mesh with the landmark warp (breed_landmarks.find + warp), instead of reading every
breed's joints by eye.

  blender -b --factory-startup --python blender/joints_by_warp.py -- <source_joints.json> <breed-id> <out.json>

Both raw meshes are put in the frame breed_from_cage.load_raw uses (length 1.995 units, as imported), measured with
paws on z = 0, warped, and written back in that frame. Real size: WITHERS_MM (breed standard midpoints) scaled like
the source (the Beagle's 270 mm/unit puts it on the Dachshund's scale).
Traps: the warp is only as good as find() on both meshes (coated heads measure as big heads; a mesh that does not
stand measures wrong); the head landmarks (eyes, ear roots) ride the warp, they are not found. Look at the result.
"""

import json
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "placeholder"))
import breed_landmarks as marks           # noqa: E402
from make_labrador_cage import measure, mid_contour   # noqa: E402

RAW = os.path.join(HERE, "reference", "raw", "hy2mv-{}-seed1234.glb")
WITHERS_MM = {   # breed standard midpoints, real dogs
    "beagle": 380, "bernese": 640, "border-collie": 510, "boxer": 590, "chihuahua": 180, "cocker-spaniel": 370,
    "corgi": 270, "dachshund": 220, "german-shepherd": 600, "golden-retriever": 560, "great-dane": 800,
    "greyhound": 730, "labrador": 570, "maltese": 230, "miniature-schnauzer": 330, "pomeranian": 200, "pug": 300,
    "shiba-inu": 380, "shih-tzu": 250, "toy-poodle": 260, "yorkshire-terrier": 200, "french-bulldog": 310}
M = 0.3   # raw units -> the metres find() expects (a few of its rules are absolute)


def load(path):
    """Imports a raw glb; returns (mesh, matrix to the load_raw frame, lowest z in that frame)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    o = next(x for x in bpy.data.objects if x not in before and x.type == "MESH")
    pts = np.array([list(o.matrix_world @ v.co) for v in o.data.vertices])
    unit = (pts[:, 1].max() - pts[:, 1].min()) / 1.995
    frame = Matrix.Scale(1 / unit, 4) @ o.matrix_world
    low = pts[:, 2].min() / unit
    return o.data, frame, low


def landmarks(mesh, frame, low):
    """find() on the mesh in metres with paws on z = 0."""
    to_m = Matrix.Scale(M, 4) @ Matrix.Translation((0, 0, -low)) @ frame
    pts = np.array([list(to_m @ v.co) for v in mesh.vertices])
    return marks.find(pts, mid_contour([(mesh, to_m)]), measure(pts)), pts


def main():
    src_json, breed, out = sys.argv[sys.argv.index("--") + 1:][:3]
    spec = json.load(open(src_json, encoding="utf-8"))
    src_breed = os.path.basename(src_json).split("_joints")[0]
    s_mesh, s_frame, s_low = load(spec["raw"])
    t_path = RAW.format(breed)
    t_mesh, t_frame, t_low = load(t_path)
    s_marks, s_pts = landmarks(s_mesh, s_frame, s_low)
    t_marks, t_pts = landmarks(t_mesh, t_frame, t_low)
    move = marks.warp(s_marks, t_marks, smooth=0.002)
    shift = spec["floor_z"]   # the source's floor in its frame (hand-read, may differ from its lowest vertex)

    def carry(p):
        q = np.array([[p[0], p[1], p[2] - shift]]) * M
        r = move(q)[0] / M
        return [round(float(r[0]), 3), round(float(r[1]), 3), round(float(r[2] + t_low), 3)]

    def walk(node):
        if isinstance(node, list) and len(node) == 3 and all(isinstance(v, (int, float)) for v in node):
            return carry(node)
        if isinstance(node, list):
            return [walk(n) for n in node]
        if isinstance(node, dict):
            return {k: walk(v) if k in ("from", "to", "joints", "head") or isinstance(v, (dict, list)) and k != "bones"
                    else v for k, v in node.items()}
        return node

    res = {"_about": f"Warped from {os.path.basename(src_json)} by joints_by_warp.py onto {os.path.basename(t_path)}"
                     " (landmark thin-plate warp). Not read by eye: check the renders.",
           "raw": t_path.replace("\\", "/"),
           "mm_per_unit": round(spec["mm_per_unit"] * WITHERS_MM[breed] / WITHERS_MM[src_breed]
                                * (s_pts[:, 2].max() / t_pts[:, 2].max()), 1),
           "floor_z": round(float(t_low), 3),
           "chains": walk(spec["chains"]), "head": walk(spec["head"])}
    json.dump(res, open(out, "w", encoding="utf-8"), indent=1)
    print("JOINTS", breed, res["mm_per_unit"], "marks", len(s_marks), len(t_marks))


if __name__ == "__main__":
    main()
