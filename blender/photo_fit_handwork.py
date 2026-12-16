"""Pull an owner's hand cage toward its breed's photos (outline and landmarks), into a NEW file the owner reviews.

Owner, 2026-12-16: "should also edit the polygon to look more closely to the image". photo_fit.fit does the pulling,
as in retopo_raw_dog (D-PHOTO-1), with:
  - cameras solved per photo on the RAW dog's landmarks (prep-mm.blend: `<Name>_target` + `<Name>_rig`) and FROZEN:
    the owner built over the raw in the same frame, and re-solving from the cage's own marks lets a camera absorb the
    very proportion error the fit should fix (retopo_raw_dog's trap);
  - the cage's landmarks (nose, eyes, ears, paws, withers) from the skeleton fitted to it (fit_rig_to_cage), nearest
    cage vertex to each; legs only pushed outward (photo_fit's rule: the photo's legs are fur, never thinner).
The owner's file is only read. The result is their file again with the half cage's vertices moved, Mirror and
Subdivision as they were, saved as <out> (never their working file).

  blender -b --factory-startup <handwork>/<id>.blend --python blender/photo_fit_handwork.py -- <id> <rigged.blend> <out.blend> [--drawing]
--drawing: fit to the owner's drawn outlines (images/<id>/drawing.json, draw.html) in the views they drew, not the photo masks.
Prints one PHOTOFIT json line: IoU and landmark error per view before and after.
Traps:
  - The Mirror modifier puts the half's own vertices first: whole[:n_half] is the half, so the fitted whole is written
    back by index. A cage whose half has vertices off x >= 0 breaks that: the run asserts it.
  - photo_fit.fit wants quads: a tri is padded (a, b, c, c) and a 5-gon split in two rows, only for the outline raster.
"""
import importlib.util
import json
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
# passes of neighbour blur on the fit's move field before it is applied. Why: unblurred, the eye area's vertices moved by up to
# 4 mm apart and flattened the owner's 2-3 mm eye slits (add_eyeballs then found a 74 mm "slit"); a blurred move keeps the outline
# change and the carved detail both.
DETAIL_PASSES = 20


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def whole_mesh(cage):
    """(points, polygon lists) of the cage with Mirror applied and Subdivision off."""
    subs = [m for m in cage.modifiers if m.type == "SUBSURF"]
    for m in subs:
        m.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get()
    me = cage.evaluated_get(dg).to_mesh()
    pts = np.array([v.co[:] for v in me.vertices])
    polys = [list(p.vertices) for p in me.polygons]
    cage.evaluated_get(dg).to_mesh_clear()
    for m in subs:
        m.show_viewport = True
    return pts, polys


def quad_rows(polys):
    rows = []
    for p in polys:
        if len(p) == 4:
            rows.append(p)
        elif len(p) == 3:
            rows.append(p + [p[2]])
        else:                                   # an n-gon: a fan of quads / padded tris
            for i in range(1, len(p) - 1, 2):
                rows.append([p[0], p[i], p[i + 1], p[min(i + 2, len(p) - 1)]])
    return np.array(rows)


def mirror_map(pts):
    key = {tuple(np.round(p, 2)): i for i, p in enumerate(pts)}
    return np.array([key.get(tuple(np.round(p * (-1, 1, 1), 2)), i) for i, p in enumerate(pts)])


def frozen_cameras(rr, pf, name, views, errors=None):
    """{view: camera} solved on the RAW dog's landmarks (prep-mm.blend) for each view in `views` (load_views shape: marks in
    that view's pixels); a view whose solve fails is dropped from `views`. `errors` (a dict, optional) is filled with each
    view's mean landmark miss in mm on the raw dog. Shared with drawing_compare.py, head_warp_handwork.py, topology_on_photo.py."""
    with bpy.data.libraries.load(rr.PREP) as (_s, dst):
        dst.objects = [f"{name}_target", f"{name}_rig"]
    raw, raw_rig = dst.objects
    raw_pts = np.array([(raw.matrix_world @ v.co)[:] for v in raw.data.vertices])
    rb = rr.bones_of(raw_rig)
    for n in list(rb):
        if not n.endswith((".L", ".R")):
            rb[n] = tuple(p * (0, 1, 1) for p in rb[n])
    raw_marks = rr.raw_landmarks(raw_pts, rb)
    cams = {}
    for view, v in list(views.items()):
        try:
            cam = pf.solve_camera(view, v["marks"], raw_marks)
            if np.isfinite(cam[0]).all() and cam[1] > 0:
                cams[view] = cam
                if errors is not None:
                    names = [n for n in v["marks"] if n in raw_marks]
                    miss = pf.project(cam, np.array([raw_marks[n] for n in names])) - np.array([v["marks"][n] for n in names])
                    errors[view] = float(np.linalg.norm(miss, axis=1).mean() / cam[1])
                continue
        except np.linalg.LinAlgError:
            pass
        del views[view]
    return cams


def drawn_views(views, breed_id):
    """Only the views the owner drew on (draw.html), each one's mask replaced by the union of their drawn part outlines,
    at the mask's size. Why: the photo masks hold fur and the bad head-34 camera; the owner's outline is the shape they want."""
    from PIL import Image, ImageDraw
    drawing = json.load(open(os.path.join(pf_photos(), breed_id, "drawing.json")))
    out = {}
    for view, v in views.items():
        strokes = drawing.get(view) or []
        if not strokes:
            continue
        rows, cols = v["mask"].shape
        im = Image.new("1", (cols, rows), 0)
        d = ImageDraw.Draw(im)
        for st in strokes:
            if len(st["points"]) > 2:
                d.polygon([(x * v["k"], y * v["k"]) for x, y in st["points"]], fill=1)
        out[view] = dict(v, mask=np.array(im, bool))
    return out


def pf_photos():
    return os.path.join(HERE, "reference", "images")


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    breed_id, rigged, out = args[:3]
    use_drawing = "--drawing" in args
    rr = load("retopo_raw_dog", "retopo_raw_dog.py")
    pf = load("photo_fit", "photo_fit.py")
    cage = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("_cage"))
    name = cage.name[:-len("_cage")]
    n_half = len(cage.data.vertices)
    assert min(v.co.x for v in cage.data.vertices) > -1e-3, "the half cage has vertices on -x: whole[:n] is not the half"
    views = pf.load_views(breed_id)
    if use_drawing:
        views = drawn_views(views, breed_id)
    cams = frozen_cameras(rr, pf, name, views)                       # 1. frozen cameras on the raw dog
    # 2. the owner's cage, whole, and its landmarks from the fitted skeleton
    pts, polys = whole_mesh(cage)
    Q = quad_rows(polys)
    tris = np.concatenate([Q[:, :3], Q[:, [0, 2, 3]]])
    with bpy.data.libraries.load(rigged) as (_s, dst):
        dst.objects = [f"{name}_rig"]
    fb = rr.bones_of(dst.objects[0])
    marks = rr.raw_landmarks(pts, fb)
    marks_ids = {n: [int(np.argmin(np.linalg.norm(pts - p, axis=1)))] for n, p in marks.items()}
    mirror = mirror_map(pts)
    E = np.array(sorted({tuple(sorted((p[i], p[(i + 1) % len(p)]))) for p in polys for i in range(len(p))}))
    deg = np.bincount(E.ravel(), minlength=len(pts)).astype(float)

    def mean(p):
        z = np.zeros_like(p)
        np.add.at(z, E[:, 0], p[E[:, 1]])
        np.add.at(z, E[:, 1], p[E[:, 0]])
        return z / deg[:, None]
    H = float(pts[:, 2].max() - pts[:, 2].min())
    belly = np.percentile(pts[np.abs(pts[:, 0]) < 8, 2], 5)
    outward = (pts[:, 2] < belly) & (not use_drawing)  # the legs below the belly; the photo's legs are fur, the owner's outline is not
    model = {n: pts[i].mean(0) for n, i in marks_ids.items()}
    judge = lambda p: {v: {"iou": round(m["iou"], 3), "markMm": round(m["landmarkMm"], 1)}
                       for v, m in pf.measure(views, pf.smoothed(p, mean), tris, {n: p[i].mean(0) for n, i in marks_ids.items()}, cams).items()}
    before = judge(pts)
    fitted, hist = pf.fit(views, pts, Q, mean, marks_ids, mirror, [], H, outward=outward, cams=cams)
    fitted = 0.5 * (fitted + fitted[mirror] * (-1, 1, 1))
    move = fitted - pts                              # the move field blurred, so the owner's small carved detail rides along whole
    for _ in range(DETAIL_PASSES):
        move = 0.5 * move + 0.5 * mean(move)
    fitted = pts + move
    after = judge(fitted)
    # 3. back onto the half (Mirror keeps the half's vertices first), centre line held on x = 0
    for i, v in enumerate(cage.data.vertices):
        x, y, z = fitted[i]
        v.co = (0.0 if abs(v.co.x) < 1e-4 else max(x, 0.0), y, z)
    cage.data.update()
    bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
    print("PHOTOFIT " + json.dumps({"breed": breed_id, "out": out, "views": sorted(views), "before": before, "after": after,
                                    "meanIou": [round(np.mean([b["iou"] for b in before.values()]), 3),
                                                round(np.mean([a["iou"] for a in after.values()]), 3)],
                                    "maxMoveMm": round(float(np.linalg.norm(fitted - pts, axis=1).max()), 1)}))


if __name__ == "__main__":
    main()
