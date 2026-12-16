"""Compare each part the owner drew on a breed photo (draw.html -> images/<id>/drawing.json) with the same part of the 3-D cage.

Owner, 2026-12-16: map each photo's parts (eyes, ears, nose, mouth, head, body, legs, tail) by hand so the cage can be edited
part by part. This reads the drawing, labels each cage vertex with a part by its strongest bone weight (PART_OF), projects
each part through the photo's camera (frozen on the raw dog, photo_fit_handwork.frozen_cameras) and scores it against the
drawn outline: IoU, size (area ratio), and offset (mm right / up of the drawing).
  blender -b --factory-startup <rigged cage .blend> --python blender/drawing_compare.py -- <id> <outdir>
Writes <outdir>/<view>_parts.png (photo dimmed, drawn outlines in the part's colour, the cage's part outline in white) and
prints one DRAWCMP json line. Traps:
  - A stroke is a closed outline only if the owner closed it; the polygon is closed from its last point to its first.
  - Eye, nose and mouth have no bones of their own (fused to the head): they are drawn but not scored.
  - Cameras are solved in full photo pixels here (the masks are 1/3 size), from images/<id>/landmarks.json.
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
COLOURS = {"eye": (40, 200, 255), "nose": (255, 60, 200), "mouth": (255, 40, 40), "ear": (255, 200, 0), "head": (120, 255, 120),
           "neck": (0, 200, 160), "body": (60, 120, 255), "leg": (255, 140, 0), "tail": (200, 100, 255)}
PART_OF = (("ear", "ear"), ("tail", "tail"), ("neck", "neck"), ("head", "head"), ("snout", "head"), ("jaw", "head"),
           ("spine", "body"), ("pelvis", "body"), ("scapula", "leg"), ("upper_arm", "leg"), ("forearm", "leg"),
           ("front_", "leg"), ("thigh", "leg"), ("shin", "leg"), ("hind_", "leg"))


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def part_of(group):
    return next((part for prefix, part in PART_OF if group.startswith(prefix)), None)


def vertex_parts(obj):
    """Part name (or None) of each vertex: its strongest vertex group's part."""
    names = [part_of(g.name) for g in obj.vertex_groups]
    out = []
    for v in obj.data.vertices:
        best = max(v.groups, key=lambda g: g.weight, default=None)
        out.append(names[best.group] if best else None)
    return np.array(out, dtype=object)


def drawn_mask(strokes, part, size):
    im = Image.new("1", size, 0)
    d = ImageDraw.Draw(im)
    for s in strokes:
        if s["part"] == part and len(s["points"]) > 2:
            d.polygon([tuple(p) for p in s["points"]], fill=1)
    return np.array(im, bool)


def outline(mask):
    inner = mask & np.roll(mask, 1, 0) & np.roll(mask, -1, 0) & np.roll(mask, 1, 1) & np.roll(mask, -1, 1)
    edge = mask & ~inner
    return edge | np.roll(edge, 1, 0) | np.roll(edge, 1, 1)


def main():
    breed_id, outdir = sys.argv[sys.argv.index("--") + 1:][:2]
    pf = load("photo_fit", "photo_fit.py")
    rr = load("retopo_raw_dog", "retopo_raw_dog.py")
    pfh = load("photo_fit_handwork", "photo_fit_handwork.py")
    drawing = json.load(open(os.path.join(IMAGES, breed_id, "drawing.json")))
    marks = json.load(open(os.path.join(IMAGES, breed_id, "landmarks.json")))
    cage = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("_cage"))
    name = cage.name[:-len("_cage")]
    views = {v: {"marks": {n: np.array(p, float) for n, p in marks[v].items()}} for v in drawing
             if not v.startswith("_") and drawing[v] and marks.get(v)}
    cams = pfh.frozen_cameras(rr, pf, name, views)
    pts, polys = pfh.whole_mesh(cage)
    parts = vertex_parts(cage)
    assert len(parts) == len(pts), "the cage must have Mirror applied (handwork_export) so groups match the whole mesh"
    tris = np.array([(p[0], p[i], p[i + 1]) for p in polys for i in range(1, len(p) - 1)])
    report = {}
    os.makedirs(outdir, exist_ok=True)
    for view, cam in cams.items():
        photo = Image.open(os.path.join(IMAGES, breed_id, f"{view}.png")).convert("RGB")
        size = photo.size
        rgb = np.asarray(photo, float) * 0.55 + 40
        report[view] = {}
        for part in sorted({s["part"] for s in drawing[view]}):
            want = drawn_mask(drawing[view], part, size)
            rgb[outline(want)] = COLOURS.get(part, (255, 255, 255))
            mine = parts[tris]
            sel = tris[(mine == part).sum(axis=1) >= 2]
            if not len(sel):
                report[view][part] = "not scored (no bones of its own)"
                continue
            got = pf.raster(cam, pts, sel, want.shape)
            rgb[outline(got)] = (255, 255, 255)
            cw, cg = np.argwhere(want).mean(0), np.argwhere(got).mean(0)       # (row, col)
            report[view][part] = {"iou": round(float((want & got).sum() / max((want | got).sum(), 1)), 3),
                                  "size": round(float(got.sum() / max(want.sum(), 1)), 2),
                                  "rightMm": round(float((cg[1] - cw[1]) / cam[1]), 1),
                                  "upMm": round(float((cw[0] - cg[0]) / cam[1]), 1)}
        Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).save(os.path.join(outdir, f"{view}_parts.png"))
    print("DRAWCMP " + json.dumps(report))


main()
