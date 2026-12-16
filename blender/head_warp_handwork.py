"""Warp the head of an owner's hand cage onto where the photos put its face landmarks, into a NEW file the owner reviews.

Owner, 2026-12-16: "i already sculpted the cage, you should be able to take and make it realistic from there, the head only
had the ear looks ok". The cage's face landmarks sat ~25 mm off the side photo: the head's proportions (muzzle length, stop,
chin) are what is off, not its outline. So:
  1. cameras solved on the raw dog and frozen (photo_fit_handwork.frozen_cameras), only views whose landmark error is under
     CAM_MAX_MM (head-34's raw camera is 30-39 mm off; at 30 it slipped in and threw the eyes 40-55 mm forward);
  2. each HEAD_MARKS landmark placed in 3-D from 2+ views (photo_fit.triangulate);
  3. the same landmarks on the cage: nose, eyes, ear roots from the fitted skeleton (retopo_raw_dog.raw_landmarks), stop and
     chin read off the cage's middle line at the photo's own share of the nose-to-eye run (cage_face_marks);
  4. a thin-plate warp (breed_landmarks.warp) carrying cage marks onto photo marks, pinned by sampled vertices behind the
     head, applied with a falloff from the head (weight 1) to the neck (0), so the body and ears' shape stay as the owner made them.
  blender -b --factory-startup <handwork>/<id>.blend --python blender/head_warp_handwork.py -- <id> <rigged.blend> <out.blend>
Prints one HEADWARP json line: landmark error per view (mm) before and after, and the largest move.
Traps: the owner's file has a Mirror modifier: the half's vertices are warped and the centre line held on x = 0; the warp is
symmetric by construction (warp() mirrors off-midline marks). The eyeballs are NOT moved: add_eyeballs reruns on the result.
"""
import importlib.util
import json
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
HEAD_MARKS = ("nose", "eye.L", "eye.R", "chin")   # not the ear roots: the ear bone is 60 mm from where the photo marks the ear root
# (it dragged the head 67 mm), and the owner keeps the ears; not the stop: its photo mark sits below the eyes, the cage's on the skull
CAM_MAX_MM = 20.0          # a view whose raw-dog camera misses its landmarks by more than this is not used
PIN_EVERY = 15             # every n-th vertex behind the neck is a pinned landmark (stays put)
SMOOTH = 2.0               # warp() smoothing, mm: lets it miss a landmark a little rather than fold the head


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def photo_share(marks, name):
    """Where `name` sits along the side photo's nose-to-eye run, as a share (0 at the nose, 1 at the eye)."""
    nose, eye = np.array(marks["nose"], float), np.array(marks["eye.L"], float)
    return float((np.array(marks[name], float) - nose) @ (eye - nose) / ((eye - nose) @ (eye - nose)))


def cage_face_marks(pts, base, side_marks):
    """{chin} on the cage's middle line: its bottom at the y the side
    photo puts it along the nose-to-eye run. `base` = the skeleton landmarks (nose, eye.L, ...)."""
    mid = pts[np.abs(pts[:, 0]) < 3]
    ny, ey = base["nose"][1], base["eye.L"][1]
    out = {}
    for name, pick in (("chin", np.argmin),):
        y = ny + photo_share(side_marks, name) * (ey - ny)
        band = mid[np.abs(mid[:, 1] - y) < 4]
        under = band[band[:, 2] < base["eye.L"][2] + 20]          # the face, not the skull top behind it
        out[name] = under[pick(under[:, 2])] * (0, 1, 1)
    return out


def main():
    breed_id, rigged, out = sys.argv[sys.argv.index("--") + 1:][:3]
    pf = load("photo_fit", "photo_fit.py")
    rr = load("retopo_raw_dog", "retopo_raw_dog.py")
    pfh = load("photo_fit_handwork", "photo_fit_handwork.py")
    bl = load("breed_landmarks", "breed_landmarks.py")
    cage = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("_cage"))
    name = cage.name[:-len("_cage")]
    marks = json.load(open(os.path.join(HERE, "reference", "images", breed_id, "landmarks.json")))
    views = {v: {"marks": {n: np.array(p, float) for n, p in m.items()}} for v, m in marks.items()
             if not v.startswith("_") and isinstance(m, dict) and m}
    cams = pfh.frozen_cameras(rr, pf, name, views)
    pts, _ = pfh.whole_mesh(cage)
    with bpy.data.libraries.load(rigged) as (_s, dst):
        dst.objects = [f"{name}_rig"]
    bones = rr.bones_of(dst.objects[0])
    base = rr.raw_landmarks(pts, bones)
    model = {n: base[n] for n in HEAD_MARKS if n in base} | cage_face_marks(pts, base, marks["side"])

    def error(m):
        out = {}
        for view, v in views.items():
            names = [n for n in v["marks"] if n in m]
            px = pf.project(cams[view], np.array([m[n] for n in names])) - np.array([v["marks"][n] for n in names])
            out[view] = round(float(np.linalg.norm(px, axis=1).mean() / cams[view][1]), 1)
        return out
    before = error(model)
    use = {v: views[v] for v in views if before[v] < CAM_MAX_MM}
    seen = {v: {"cam": cams[v]} for v in use}
    target = pf.triangulate(use, seen, [n for n in HEAD_MARKS if n in model])
    neck_y = bones["neck.01"][0][1]
    head_y = bones["head"][0][1]
    pins = {f"pin{i}": pts[i] for i in range(0, len(pts), PIN_EVERY) if pts[i][1] > neck_y and pts[i][0] >= 0}
    src = {n: model[n] for n in target} | pins
    dst = dict(target) | pins
    moved = bl.warp(src, dst, smooth=SMOOTH)(pts) - pts
    fall = np.clip((neck_y - pts[:, 1]) / max(neck_y - head_y, 1.0), 0.0, 1.0)   # 1 at the head joint and ahead, 0 at the neck root
    fitted = pts + moved * fall[:, None]
    after = error({n: fitted[np.argmin(np.linalg.norm(pts - model[n], axis=1))] if n not in ("stop", "chin") else
                   model[n] + moved[np.argmin(np.linalg.norm(pts - model[n], axis=1))] * fall[np.argmin(np.linalg.norm(pts - model[n], axis=1))]
                   for n in model})
    n_half = len(cage.data.vertices)
    for i, v in enumerate(cage.data.vertices):         # Mirror keeps the half's vertices first in the evaluated mesh
        x, y, z = fitted[i]
        v.co = (0.0 if abs(v.co.x) < 1e-4 else max(x, 0.0), y, z)
    cage.data.update()
    bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
    print("HEADWARP " + json.dumps({"breed": breed_id, "views": sorted(use), "markMmBefore": before, "markMmAfter": after,
                                    "targets": {n: np.round(p, 1).tolist() for n, p in target.items()},
                                    "cage": {n: np.round(model[n], 1).tolist() for n in target},
                                    "maxMoveMm": round(float(np.linalg.norm(moved * fall[:, None], axis=1)[:n_half].max()), 1)}))


if __name__ == "__main__":
    main()
