"""Make a layered Photoshop sheet of a breed photo's part structure, for the owner to review and correct.

Owner, 2026-12-16: map each photo's parts first (eyes, ears, nose, mouth, then body, tail, legs, each separately),
draw quads on them, keep the photo untouched and put the structure on separate Photoshop layers to edit.
Input: images/<id>/structure.json (part outlines per view, see its _about). Output: images/<id>/structure/<view>.psd
with layers, bottom to top: `photo` (the photo as it is), per part `<part> outline` and `<part> quads`, `landmarks`;
plus <view>_preview.png (all layers flattened) to look at without Photoshop.

  python blender/reference/structure_sheet.py <id> [<view> ...]
Quads, by kind:
  ring  - loops round the part (RING_LOOPS, scaled to the centre) joined by RING_SPOKES spokes: the loops a 3-D eye or
          nose needs round it;
  line  - a strip along the line, RIBBON_PX each side (the lip line: a loop above and below it);
  strip - the part cut across its long axis (PCA) into n slices, each slice split into m: a tube's rings seen side on.
Trap: the quads are a picture for review, regenerated from the outlines each run; the outlines are what is kept.
Reading the owner's edits back is not written yet (next step: one layer per part keeps it one shape to read).
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from psd_tools import PSDImage
from psd_tools.api.layers import PixelLayer

IMAGES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images")
RING_LOOPS = (1.0, 0.66, 0.33)
RING_SPOKES = 8
RIBBON_PX = 10
COLOURS = {"eye": (40, 200, 255), "nose": (255, 60, 200), "mouth": (255, 40, 40), "ear": (255, 200, 0),
           "head": (120, 255, 120), "neck": (0, 200, 160), "body": (60, 120, 255), "leg": (255, 140, 0),
           "tail": (200, 100, 255)}


def colour(part):
    return COLOURS.get(part.split(".")[0], (255, 255, 255))


def crossing(poly, origin, direction):
    """Parameters t where the line origin + t * direction crosses the closed polygon's edges."""
    ts = []
    for a, b in zip(poly, np.roll(poly, -1, axis=0)):
        m = np.column_stack([direction, a - b])
        if abs(np.linalg.det(m)) < 1e-9:
            continue
        t, s = np.linalg.solve(m, a - origin)
        if 0 <= s <= 1:
            ts.append(t)
    return sorted(ts)


def strip_quads(poly, n, m):
    """Lines of an n x m quad grid laid across the polygon's long axis: (rungs, rails) as point lists."""
    c = poly.mean(axis=0)
    axis = np.linalg.svd(poly - c)[2][0]
    across = np.array([-axis[1], axis[0]])
    along = (poly - c) @ axis
    lo, hi = along.min(), along.max()
    rungs = []
    for k in range(n + 1):
        o = c + axis * (lo + (hi - lo) * (0.02 + 0.96 * k / n))
        ts = crossing(poly, o, across)
        if len(ts) >= 2:
            a, b = o + across * ts[0], o + across * ts[-1]
            rungs.append([a + (b - a) * j / m for j in range(m + 1)])
    rails = [[r[j] for r in rungs] for j in range(m + 1)] if rungs else []
    return rungs, rails


def ring_quads(poly):
    c = poly.mean(axis=0)
    loops = [c + (poly - c) * s for s in RING_LOOPS]
    spokes = [[loops[0][int(i * len(poly) / RING_SPOKES)] * 1, c + (loops[0][int(i * len(poly) / RING_SPOKES)] - c) * RING_LOOPS[-1]]
              for i in range(RING_SPOKES)]
    return [list(l) + [l[0]] for l in loops], spokes


def line_quads(line):
    d = np.gradient(line, axis=0)
    nrm = np.column_stack([-d[:, 1], d[:, 0]]) / np.linalg.norm(d, axis=1)[:, None]
    rows = [line + nrm * RIBBON_PX * s for s in (-1, -0.5, 0, 0.5, 1)]
    return [list(r) for r in rows], [[r[i] for r in rows] for i in range(len(line))]


def layer_image(size, draw_fn):
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(im))
    return im


def sheet(breed_id, view, parts, marks):
    photo = Image.open(os.path.join(IMAGES, breed_id, f"{view}.png")).convert("RGBA")
    size = photo.size
    layers = [("photo", photo)]
    for name, part in parts.items():
        if name.startswith("_"):
            continue
        pts = np.array(part["points"], float)
        col = colour(name)
        flat = [tuple(p) for p in pts]
        closed = part["kind"] != "line"
        layers.append((f"{name} outline", layer_image(size, lambda d: d.line(flat + ([flat[0]] if closed else []), fill=col + (255,), width=3))))
        if part["kind"] == "ring":
            a, b = ring_quads(pts)
        elif part["kind"] == "line":
            a, b = line_quads(pts)
        else:
            a, b = strip_quads(pts, part.get("n", 4), part.get("m", 2))
        layers.append((f"{name} quads", layer_image(size, lambda d: [d.line([tuple(p) for p in seg], fill=col + (170,), width=1)
                                                                    for seg in list(a) + list(b) if len(seg) > 1])))
    def draw_marks(d):
        for n, (x, y) in marks.items():
            d.ellipse([x - 5, y - 5, x + 5, y + 5], outline=(255, 255, 255, 255), width=2)
            d.text((x + 7, y - 7), n, fill=(255, 255, 255, 255))
    layers.append(("landmarks", layer_image(size, draw_marks)))
    out = os.path.join(IMAGES, breed_id, "structure")
    os.makedirs(out, exist_ok=True)
    psd = PSDImage.new("RGB", size)
    for name, im in layers:
        psd.append(PixelLayer.frompil(im, psd, name))
    psd.save(os.path.join(out, f"{view}.psd"))
    flat = photo.copy()
    for _, im in layers[1:]:
        flat.alpha_composite(im)
    flat.convert("RGB").save(os.path.join(out, f"{view}_preview.png"))
    return len(layers)


def main(argv):
    breed_id, views = argv[0], argv[1:]
    data = json.load(open(os.path.join(IMAGES, breed_id, "structure.json")))
    marks = json.load(open(os.path.join(IMAGES, breed_id, "landmarks.json")))
    for view in views or [v for v in data if not v.startswith("_")]:
        n = sheet(breed_id, view, data[view], marks.get(view, {}))
        print(f"{breed_id}/{view}: {n} layers")


if __name__ == "__main__":
    main(sys.argv[1:])
