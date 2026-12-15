"""PHOTO SHEET - a built dog judged against ALL its breed's photos: every photo, and under it the dog drawn
from that photo's camera beside the raw target from the same camera (which differences are Hunyuan's, which
ours) and, for the head views, its base-mesh wire, with IoU and landmark error. One row per view, two sheets.

Two steps, because Blender's Python has no image library and plain Python has no Blender:
  B = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup
  B <dogs.blend> --python blender/reference/photo_sheet.py -- "<Dog name>" <breed-id> <out-prefix>
      renders <out-prefix>_<view>[_wire].png and writes <out-prefix>.json ({view: iou, landmarkMm, cam (R rows, s, t)})
  python blender/reference/photo_sheet.py --compose <breed-id> <out-prefix> <sheet.jpg>   (writes <sheet>_1.jpg, _2.jpg, _3.jpg head close-ups)
  --show "<object>" (render step): the cameras are still solved on the dog's landmarks, but the result and wire
      cells (and the IoU) are that object, e.g. a retopologised head on the cut body (retopo_head.py, R1).
  --views front,head-front,... (compose step): ONE sheet at <sheet.jpg>, those rows, then their head close-ups.
  --ears (compose step, with --views): ONE sheet of close-ups round the ears and eyes of every asked view.
  --face (compose step, with --views): ONE sheet: the asked rows, their head close-ups (side too), then an eye
      close-up and a mouth close-up of each asked head view (retopo_face.py, R2).
The cameras are photo_fit's (solved from landmarks.json); the numbers are photo_fit.measure on the
subdivided rest mesh, the one that prints. Views in BAD_PHOTOS are not in masks.npz: listed, not drawn.
Trap: the subdivided mesh keeps the cage's vertices first, in order (Blender's Catmull-Clark), so the
landmarks (cage vertex indices) are read on the evaluated mesh by index; checked by count.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.path.dirname(HERE)


def render(name, breed_id, prefix, show=None):
    import bpy
    from mathutils import Matrix
    sys.argv = [sys.argv[0]]
    import importlib.util
    spec = importlib.util.spec_from_file_location("make_dog", os.path.join(BLENDER, "make_dog.py"))
    md = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(md)
    pf = md.photo_fit
    coll = md.k9.find_dog(name)
    body = next(o for o in coll.all_objects if o.type == "MESH" and o.name.endswith("_body"))
    rig = next(o for o in coll.all_objects if o.type == "ARMATURE")
    target = bpy.data.objects.get(f"{name}_target")
    arm = [m for m in body.modifiers if m.type == "ARMATURE"]
    for m in arm:
        m.show_viewport = m.show_render = False
    cage_pts = np.array([v.co[:] for v in body.data.vertices])
    if "k9_piece" in body.data.attributes:                   # a base v2 dog (make_dog_v2.py): no old master tags
        spec2 = importlib.util.spec_from_file_location("make_dog_v2", os.path.join(BLENDER, "make_dog_v2.py"))
        v2 = importlib.util.module_from_spec(spec2)
        spec2.loader.exec_module(v2)
        marks_at = v2.model_landmarks(body, rig, cage_pts)
    else:
        marks_at = md.model_landmarks(body, rig, md.Parts(breed_id), cage_pts)
    ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = ev.to_mesh()
    pts = np.array([v.co[:] for v in mesh.vertices])
    mesh.calc_loop_triangles()
    tris = np.array([t.vertices[:] for t in mesh.loop_triangles])
    ev.to_mesh_clear()
    assert len(pts) > len(cage_pts), "no subdivision on the body"
    model = {n: pts[i].mean(0) for n, i in marks_at.items()}
    views = pf.load_views(breed_id)
    seen = pf.measure(views, pts, tris, model)
    if show:                                                  # same cameras (the dog's landmarks), another mesh drawn
        body = bpy.data.objects[show]
        ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = ev.to_mesh()
        pts = np.array([v.co[:] for v in mesh.vertices])
        mesh.calc_loop_triangles()
        tris = np.array([t.vertices[:] for t in mesh.loop_triangles])
        ev.to_mesh_clear()
        for view, v in views.items():
            drawn = pf.raster(seen[view]["cam"], pts, tris, v["mask"].shape)
            seen[view]["iou"] = float((drawn & v["mask"]).sum() / max((drawn | v["mask"]).sum(), 1))
    scene = bpy.context.scene
    for o in scene.objects:
        o.hide_render = True
    body.hide_render = False
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.film_transparent = False
    sh = scene.display.shading
    sh.light, sh.color_type = "STUDIO", "OBJECT"
    body.color = (0.8, 0.7, 0.58, 1)
    scene.world = bpy.data.worlds.new("w")
    scene.world.color = (0.78, 0.78, 0.8)
    cam = bpy.data.objects.new("judge", bpy.data.cameras.new("judge"))
    cam.data.type = "ORTHO"
    scene.collection.objects.link(cam)
    scene.camera = cam
    if target:
        for c in target.users_collection:                    # Reference collections are render-off in dogs.blend
            while c:
                c.hide_render = False
                c = next((p for p in bpy.data.collections if c.name in p.children), None)
        target.color = (0.62, 0.7, 0.78, 1)
        target.matrix_world = body.matrix_world               # imported into the dog's own frame (set_target.py)
    wire = bpy.data.objects.new("judge_wire", body.data)
    scene.collection.objects.link(wire)
    wire.matrix_world = body.matrix_world
    wm = wire.modifiers.new("wf", "WIREFRAME")
    wm.use_replace, wm.thickness = True, 0.6
    wire.color = (0.05, 0.05, 0.08, 1)
    out = {}
    for view, v in views.items():
        R, s, t = seen[view]["cam"]
        rows, cols = v["mask"].shape
        scene.render.resolution_x, scene.render.resolution_y = cols * 2, rows * 2
        middle = R[0] * (cols / 2 - t[0]) / s + R[1] * (t[1] - rows / 2) / s
        size = np.ptp(pts, 0).max()
        m = Matrix(np.column_stack([R[0], R[1], R[2]]).tolist()).to_4x4()
        m.translation = tuple(middle + R[2] * size * 3)
        cam.matrix_world = body.matrix_world @ m
        cam.data.ortho_scale, cam.data.clip_end = max(rows, cols) / s, size * 10
        shots = [("", False)] + ([("_wire", True)] if view in pf.HEAD_VIEWS or show else [])
        for tag, wired in shots:
            for md_ in body.modifiers:
                if md_.type in ("MULTIRES", "SUBSURF"):
                    md_.show_render = not wired
            wire.hide_render = not wired
            # a shown mesh with materials (retopo_face's dark eyeballs) in their colours; the wire one colour
            sh.color_type = "MATERIAL" if len(body.data.materials) > 1 and not wired else "OBJECT"
            scene.render.filepath = f"{prefix}_{view}{tag}.png"
            bpy.ops.render.render(write_still=True)
        wire.hide_render = True                               # left on after a head view's wire shot, it drew into the target cell
        sh.color_type = "OBJECT"
        for md_ in body.modifiers:
            if md_.type in ("MULTIRES", "SUBSURF"):
                md_.show_render = True
        if target:                                            # the raw target at the same camera: Hunyuan's error vs ours
            body.hide_render, target.hide_render = True, False
            scene.render.filepath = f"{prefix}_{view}_target.png"
            bpy.ops.render.render(write_still=True)
            body.hide_render, target.hide_render = False, True
        out[view] = {"iou": round(seen[view]["iou"], 3), "landmarkMm": None if show else round(seen[view]["landmarkMm"], 1),
                     "cam": [np.asarray(R).tolist(), float(s), np.asarray(t).tolist()]}   # retopo_face --cams triangulates the photo's eyes through these
    bpy.data.objects.remove(wire)
    with open(prefix + ".json", "w") as f:
        json.dump({"breed": breed_id, "views": out}, f)
    print(json.dumps({"k9": "photo-sheet", "breed": breed_id, "views": out}))


HEAD_MARKS = ("ear_", "eye.", "nose", "chin", "stop")
EAR_MARKS = ("ear_", "eye.")         # --ears: the ears and the eyes (every head view has an eye to size the crop)


def head_box(marks, shape, names=HEAD_MARKS):
    """(x0, y0, x1, y1) a square round the landmarks starting with `names` (default the head's: ears, eyes,
    nose, chin) with a margin, in the photo's pixels and inside it; None when the view has too few of them."""
    pts = np.array([p for n, p in marks.items() if n.startswith(names)], float)
    if len(pts) < 3:
        return None
    c, half = 0.5 * (pts.min(0) + pts.max(0)), 0.65 * np.ptp(pts, 0).max()
    x0, y0 = np.clip(c - half, 0, None).astype(int)
    x1, y1 = np.minimum(c + half, (shape[1], shape[0])).astype(int)
    return x0, y0, x1, y1


def mark_box(marks, shape, centre, half_share, names=HEAD_MARKS):
    """(x0, y0, x1, y1) a square round the point `centre` ((x, y) photo px), its half side `half_share` of the
    head's landmark spread (head_box's); None when the view has too few landmarks."""
    pts = np.array([p for n, p in marks.items() if n.startswith(names)], float)
    if len(pts) < 3:
        return None
    half = half_share * np.ptp(pts, 0).max()
    x0, y0 = np.clip(np.asarray(centre, float) - half, 0, None).astype(int)
    x1, y1 = np.minimum(np.asarray(centre, float) + half, (shape[1], shape[0])).astype(int)
    return x0, y0, x1, y1


FACE_CUTS = (("eye", ("eye.L", "eye.R"), 0.13), ("mouth", ("nose", "chin"), 0.3))   # --face: what, its landmarks, half size


def compose(breed_id, prefix, sheet, only=None, ears=False, face=False):
    """One row per view: photo | raw target | our dog | (head views) base-mesh wire, all at the photo's solved
    camera and scale; split in two sheets (<sheet>_1.jpg, _2.jpg) to stay readable (1920 px wide), and a
    third (<sheet>_3.jpg) of head close-ups of the head views: the same cells cut to the photo's head.
    Trap: every render has the photo's own frame (photo_fit's camera), so one crop in shares of the picture
    cuts the same head out of all four cells. `ears`: ONE sheet of close-ups only, of every asked view (side and
    rear-34 too), cut round the ears and eyes (EAR_MARKS)."""
    import cv2
    sys.path.insert(0, HERE)
    from silhouette_iou import BAD_PHOTOS, PHOTOS
    from photo_masks import VIEWS
    got = json.load(open(prefix + ".json"))["views"]
    marks = json.load(open(os.path.join(PHOTOS, breed_id, "landmarks.json")))

    def row(label, cells):
        cells = [cv2.resize(c, (480, round(480 * c.shape[0] / c.shape[1]))) for c in cells]
        height = max(c.shape[0] for c in cells)
        cells = [np.vstack([c, np.full((height - c.shape[0], 480, 3), 255, np.uint8)]) for c in cells]
        cells += [np.full_like(cells[0], 255)] * (4 - len(cells))
        head = np.full((34, 1920, 3), 255, np.uint8)
        cv2.putText(head, label, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 160), 2)
        return np.vstack([head, np.hstack(cells)])
    rows, close, parts = [], [], []
    for view in (only or VIEWS):
        photo = cv2.imread(os.path.join(PHOTOS, breed_id, view + ".png"))
        if photo is None:
            continue
        cells = [photo] + [cv2.imread(f"{prefix}_{view}{tag}.png") for tag in ("_target", "", "_wire")
                           if os.path.exists(f"{prefix}_{view}{tag}.png")]
        label = (f"{view}  IoU {got[view]['iou']:.2f}  " + (f"landmarks {got[view]['landmarkMm']:.1f} mm" if got[view]["landmarkMm"] is not None
                 else "(cameras of the fitted dog)") + "   |  photo | raw target | result | wire"
                 if view in got else f"{view}  SKIPPED: {BAD_PHOTOS.get(breed_id, {}).get(view, 'no photo')}")
        rows.append(row(label, cells))
        if ears:
            box = head_box(marks.get(view, {}), photo.shape, EAR_MARKS) if view in got else None
        else:
            heads = ("front", "head-front", "head-34") + (("side",) if face else ())
            box = head_box(marks.get(view, {}), photo.shape) if view in heads and view in got else None
        if face and view in ("head-front", "head-34") and view in got:
            m = marks.get(view, {})
            for what, names, half in FACE_CUTS:
                seen = [m[n] for n in names if n in m]
                if what == "eye" and seen:
                    seen = seen[:1]                                # one eye: the first the photo shows
                if len(seen) == (1 if what == "eye" else 2):
                    fbox = mark_box(m, photo.shape, np.mean(seen, 0) + (0 if what == "eye" else 0.25 * (seen[1][1] - seen[0][1])) * np.array((0, 1)), half)
                    sh = np.array(fbox, float) / (photo.shape[1], photo.shape[0], photo.shape[1], photo.shape[0])
                    cutf = lambda c, sh=sh: c[round(sh[1] * c.shape[0]):round(sh[3] * c.shape[0]), round(sh[0] * c.shape[1]):round(sh[2] * c.shape[1])]
                    parts.append(row(f"{view} {what} close-up   |  photo | raw target | result | wire", [cutf(c) for c in cells]))
        if box:
            share = np.array(box, float) / (photo.shape[1], photo.shape[0], photo.shape[1], photo.shape[0])
            cut = lambda c: c[round(share[1] * c.shape[0]):round(share[3] * c.shape[0]), round(share[0] * c.shape[1]):round(share[2] * c.shape[1])]
            close.append(row(f"{view} {'ears' if ears else 'close-up'}   |  photo | raw target | result | wire", [cut(c) for c in cells]))
    if ears:
        cv2.imwrite(sheet, np.vstack(close), [cv2.IMWRITE_JPEG_QUALITY, 85])
        return
    if only:                                                  # one sheet: the asked rows, then their close-ups
        cv2.imwrite(sheet, np.vstack(rows + close + parts), [cv2.IMWRITE_JPEG_QUALITY, 85])
        return
    half = (len(rows) + 1) // 2
    stem = os.path.splitext(sheet)[0]
    for n, part in enumerate((rows[:half], rows[half:], close), 1):
        if part:
            cv2.imwrite(f"{stem}_{n}.jpg", np.vstack(part), [cv2.IMWRITE_JPEG_QUALITY, 85])


if __name__ == "__main__":
    if "--compose" in sys.argv:
        a = sys.argv[sys.argv.index("--compose") + 1:]
        compose(a[0], a[1], a[2], a[a.index("--views") + 1].split(",") if "--views" in a else None, "--ears" in a, "--face" in a)
    else:
        a = sys.argv[sys.argv.index("--") + 1:]
        render(a[0], a[1], a[2], a[a.index("--show") + 1] if "--show" in a else None)
