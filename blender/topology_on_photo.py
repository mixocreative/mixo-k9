"""Draw a cage's visible wireframe over each breed photo it has a good camera for: where the owner's edge loops sit on the dog.

Owner, 2026-12-16: "imagine the topology from side and front and all the images, create photo from raw reference photos,
then let me see, then you can rebuild from photo". The cage IS the topology: its edges are projected through each photo's
camera (solved on the raw dog and frozen, photo_fit_handwork.frozen_cameras), hidden edges dropped by a depth buffer, and
drawn on the untouched photo. The owner corrects on top in draw.html, which shows these as its "mesh" layer.
  blender -b --factory-startup <file with *_cage> --python blender/topology_on_photo.py -- <id> [<outdir>]
Writes reference/images/<id>/topology/<view>.png (photo + wireframe) and <view>_wire.png (wireframe alone, transparent).
Traps:
  - Cameras are orthographic (photo_fit.project): depth is the point's distance along the camera's back axis, larger = nearer.
  - A view whose camera misses its landmarks by more than CAM_MAX_MM is skipped (head-34: 30-39 mm, the lines would lie).
  - The depth buffer is built at 1/DEPTH_DIV of the photo size; DEPTH_TOL_MM keeps an edge lying on the surface visible.
"""
import importlib.util
import json
import os
import sys

import bpy
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
IMAGES = os.path.join(HERE, "reference", "images")
CAM_MAX_MM = 20.0
SKIP_VIEWS = ("head-34",)     # its raw camera passes on landmarks (15.9 mm) but the wireframe lands off the head: checked by eye, 2026-12-16
DEPTH_DIV = 2
DEPTH_TOL_MM = 2.5
SAMPLES = 6                   # points tested along each edge
LINE = (0, 255, 255, 230)


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def depth_buffer(uv, depth, tris, shape):
    """Nearest depth per pixel (shape rows, cols) of the triangles; -inf where none."""
    buf = np.full(shape, -np.inf)
    rows, cols = shape
    for a, b, c in tris:
        p = uv[[a, b, c]]
        x0, y0 = np.maximum(np.floor(p.min(0)).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(p.max(0)).astype(int), (cols - 1, rows - 1))
        if x1 < x0 or y1 < y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        d = (p[1, 1] - p[2, 1]) * (p[0, 0] - p[2, 0]) + (p[2, 0] - p[1, 0]) * (p[0, 1] - p[2, 1])
        if abs(d) < 1e-9:
            continue
        w0 = ((p[1, 1] - p[2, 1]) * (xs - p[2, 0]) + (p[2, 0] - p[1, 0]) * (ys - p[2, 1])) / d
        w1 = ((p[2, 1] - p[0, 1]) * (xs - p[2, 0]) + (p[0, 0] - p[2, 0]) * (ys - p[2, 1])) / d
        w2 = 1 - w0 - w1
        inside = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
        z = w0 * depth[a] + w1 * depth[b] + w2 * depth[c]
        region = buf[y0:y1 + 1, x0:x1 + 1]
        np.maximum(region, np.where(inside, z, -np.inf), out=region)
    return buf


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    breed_id = args[0]
    pf = load("photo_fit", "photo_fit.py")
    rr = load("retopo_raw_dog", "retopo_raw_dog.py")
    pfh = load("photo_fit_handwork", "photo_fit_handwork.py")
    cage = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("_cage"))
    name = cage.name[:-len("_cage")]
    marks = json.load(open(os.path.join(IMAGES, breed_id, "landmarks.json")))
    views = {v: {"marks": {n: np.array(p, float) for n, p in m.items()}} for v, m in marks.items()
             if not v.startswith("_") and isinstance(m, dict) and m}
    miss = {}
    cams = pfh.frozen_cameras(rr, pf, name, views, miss)
    cams = {v: c for v, c in cams.items() if miss[v] < CAM_MAX_MM and v not in SKIP_VIEWS}
    pts, polys = pfh.whole_mesh(cage)
    tris = np.array([(p[0], p[i], p[i + 1]) for p in polys for i in range(1, len(p) - 1)])
    edges = np.array(sorted({tuple(sorted((p[i], p[(i + 1) % len(p)]))) for p in polys for i in range(len(p))}))
    outdir = args[1] if len(args) > 1 else os.path.join(IMAGES, breed_id, "topology")   # default: the folder draw.html shows
    os.makedirs(outdir, exist_ok=True)
    report = {}
    for view, cam in cams.items():
        photo = Image.open(os.path.join(IMAGES, breed_id, f"{view}.png")).convert("RGBA")
        R, s, t = cam
        uv = pf.project(cam, pts)
        depth = pts @ R[2]
        shape = (photo.size[1] // DEPTH_DIV, photo.size[0] // DEPTH_DIV)
        buf = depth_buffer(uv / DEPTH_DIV, depth, tris, shape)
        wire = Image.new("RGBA", photo.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(wire)
        shown = 0
        for a, b in edges:
            k = np.linspace(0, 1, SAMPLES)[:, None]
            q, dq = uv[a] + (uv[b] - uv[a]) * k, depth[a] + (depth[b] - depth[a]) * k[:, 0]
            c = np.clip((q / DEPTH_DIV).astype(int), 0, (shape[1] - 1, shape[0] - 1))
            vis = dq >= buf[c[:, 1], c[:, 0]] - DEPTH_TOL_MM
            for i in range(SAMPLES - 1):
                if vis[i] and vis[i + 1]:
                    draw.line([tuple(q[i]), tuple(q[i + 1])], fill=LINE, width=1)
            shown += int(vis.all())
        wire.save(os.path.join(outdir, f"{view}_wire.png"))
        Image.alpha_composite(photo, wire).convert("RGB").save(os.path.join(outdir, f"{view}.png"))
        report[view] = {"edgesShown": shown, "edges": len(edges), "camMissMm": round(miss[view], 1)}
    print("TOPOLOGY " + json.dumps({"breed": breed_id, "views": report, "skipped": sorted(set(views) ^ set(cams))}))


if __name__ == "__main__":
    main()
