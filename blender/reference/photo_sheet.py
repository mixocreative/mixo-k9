"""PHOTO SHEET - a built dog judged against ALL its breed's photos: every photo, and under it the dog drawn
from that photo's camera (and, for the head views, its base-mesh wire), with IoU and landmark error.

Two steps, because Blender's Python has no image library and plain Python has no Blender:
  B = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup
  B <dogs.blend> --python blender/reference/photo_sheet.py -- "<Dog name>" <breed-id> <out-prefix>
      renders <out-prefix>_<view>[_wire].png and writes <out-prefix>.json ({view: iou, landmarkMm, cam})
  python blender/reference/photo_sheet.py --compose <breed-id> <out-prefix> <sheet.jpg>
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


def render(name, breed_id, prefix):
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
    arm = [m for m in body.modifiers if m.type == "ARMATURE"]
    for m in arm:
        m.show_viewport = m.show_render = False
    cage_pts = np.array([v.co[:] for v in body.data.vertices])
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
        shots = [("", False)] + ([("_wire", True)] if view in pf.HEAD_VIEWS else [])
        for tag, wired in shots:
            for md_ in body.modifiers:
                if md_.type == "MULTIRES":
                    md_.show_render = not wired
            wire.hide_render = not wired
            scene.render.filepath = f"{prefix}_{view}{tag}.png"
            bpy.ops.render.render(write_still=True)
        for md_ in body.modifiers:
            if md_.type == "MULTIRES":
                md_.show_render = True
        out[view] = {"iou": round(seen[view]["iou"], 3), "landmarkMm": round(seen[view]["landmarkMm"], 1)}
    bpy.data.objects.remove(wire)
    with open(prefix + ".json", "w") as f:
        json.dump({"breed": breed_id, "views": out}, f)
    print(json.dumps({"k9": "photo-sheet", "breed": breed_id, "views": out}))


def compose(breed_id, prefix, sheet):
    import cv2
    sys.path.insert(0, HERE)
    from silhouette_iou import BAD_PHOTOS, PHOTOS
    from photo_masks import VIEWS
    got = json.load(open(prefix + ".json"))["views"]
    cols = []
    for view in VIEWS:
        photo = cv2.imread(os.path.join(PHOTOS, breed_id, view + ".png"))
        if photo is None:
            continue
        cells = [photo]
        for tag in ("", "_wire"):
            if os.path.exists(f"{prefix}_{view}{tag}.png"):
                cells.append(cv2.imread(f"{prefix}_{view}{tag}.png"))
        cells = [cv2.resize(c, (480, round(480 * c.shape[0] / c.shape[1]))) for c in cells]
        label = (f"{view}  IoU {got[view]['iou']:.2f}  landmarks {got[view]['landmarkMm']:.1f} mm" if view in got
                 else f"{view}  SKIPPED: {BAD_PHOTOS.get(breed_id, {}).get(view, 'no photo')}")
        cv2.putText(cells[0], label, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 160), 2)
        col = np.vstack(cells)
        cols.append(col)
    height = max(c.shape[0] for c in cols)
    cols = [np.vstack([c, np.full((height - c.shape[0], 480, 3), 255, np.uint8)]) for c in cols]
    half = (len(cols) + 1) // 2
    top, bottom = np.hstack(cols[:half]), np.hstack(cols[half:] + [np.full_like(cols[0], 255)] * (half - len(cols[half:])))
    cv2.imwrite(sheet, np.vstack([top, bottom]), [cv2.IMWRITE_JPEG_QUALITY, 85])


if __name__ == "__main__":
    if "--compose" in sys.argv:
        a = sys.argv[sys.argv.index("--compose") + 1:]
        compose(a[0], a[1], a[2])
    else:
        a = sys.argv[sys.argv.index("--") + 1:]
        render(a[0], a[1], a[2])
