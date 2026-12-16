"""Imagine a quad topology on each breed photo, inside the owner's own drawn part outlines, for the owner to judge first.

Owner, 2026-12-16: "you should imagine that on image first" - design the edge loops on the photo before anything is built.
Input: images/<id>/drawing.json (draw.html: one closed outline per stroke, tagged with its part). Output:
images/<id>/imagined/<view>.png (photo + loops) and <view>_wire.png (loops alone), shown by draw.html's "Imagined" layer.
  python blender/reference/imagine_topology.py <id> [<view> ...]
Each stroke gets loops by its part (LAYOUT):
  ring  - eye, nose: RING_LOOPS loops round it, RING_SPOKES spokes; the loops an eye or nostril needs round it;
  ribbon- mouth: a strip along the lip line, a loop above and below;
  tube  - everything else: the outline split at its two ends (furthest apart along its long axis) into two sides, each side
          resampled to the same number of points by arc length and joined rung by rung (a Coons-style grid): the rungs are
          the part's rings seen side on, and they bend with the part (neck, tail) where straight slices would not.
Legs and ears take their rings along the picture's up-down (AXIS); a nearer part hides the lines drawn under it (far to near:
by part, legs by how low their paw sits), except eye, nose and mouth. Trap: rung count comes from the part's length over its width so the quads stay near square; `across` is how many quads one
ring has across the visible side (the far side is the mirror, not drawn).
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

IMAGES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images")
RING_LOOPS = (1.0, 0.7, 0.4)
RING_SPOKES = 8
RIBBON_PX = 8
LAYOUT = {"eye": "ring", "nose": "ring", "mouth": "ribbon", "ear": 3, "head": 6, "neck": 4, "body": 6, "leg": 3, "tail": 2}
AXIS = {"leg": (0.0, 1.0), "ear": (0.0, 1.0)}   # image axis a part's rings run along (top to bottom); others: the outline's long axis
SEE_THROUGH = ("eye", "nose", "mouth")         # drawn on the head, hide nothing under them
COLOURS = {"eye": (40, 200, 255), "nose": (255, 60, 200), "mouth": (255, 40, 40), "ear": (255, 200, 0),
           "head": (120, 255, 120), "neck": (0, 220, 180), "body": (90, 150, 255), "leg": (255, 150, 30), "tail": (210, 120, 255)}


def resample(points, n, closed=False):
    """n points evenly spaced by arc length along the polyline (closed: back to the start)."""
    p = np.asarray(points, float)
    if closed:
        p = np.vstack([p, p[:1]])
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    t = np.linspace(0, d[-1], n)
    return np.column_stack([np.interp(t, d, p[:, 0]), np.interp(t, d, p[:, 1])])


def tube(outline, across):
    """(rungs, rails) point lists of a quad grid filling a closed outline along its long axis."""
    p = resample(outline, 240, closed=True)[:-1]
    c = p.mean(axis=0)
    axis = np.linalg.svd(p - c)[2][0]
    s = (p - c) @ axis
    i0, i1 = int(np.argmin(s)), int(np.argmax(s))
    m = len(p)
    side_a = p[[(i0 + k) % m for k in range((i1 - i0) % m + 1)]]
    side_b = p[[(i0 - k) % m for k in range((i0 - i1) % m + 1)]]
    length = 0.5 * (np.linalg.norm(np.diff(side_a, axis=0), axis=1).sum() + np.linalg.norm(np.diff(side_b, axis=0), axis=1).sum())
    width = np.median(np.linalg.norm(resample(side_a, 30) - resample(side_b, 30), axis=1))
    n = max(3, int(round(length / max(width / across, 1.0))))
    a, b = resample(side_a, n + 1), resample(side_b, n + 1)
    rungs = [[a[k] + (b[k] - a[k]) * j / across for j in range(across + 1)] for k in range(n + 1)]
    rails = [[r[j] for r in rungs] for j in range(across + 1)]
    return rungs, rails


def sliced(outline, across, axis):
    """(rungs, rails) of a grid cut straight across `axis` (an image direction) at even levels between the outline's ends:
    each rung runs between the outline's outermost crossings at that level. For legs and ears: matching the two sides point
    by point drew diagonal rungs where an irregular leg outline's sides differ in length (Dachshund front view)."""
    p = resample(outline, 240, closed=True)[:-1]
    axis = np.asarray(axis, float)
    side = np.array([-axis[1], axis[0]])
    s = p @ axis

    def cut_at(level):
        q = p - axis * level
        cut = []
        for a, b in zip(q, np.roll(q, -1, axis=0)):
            da, db = a @ axis, b @ axis
            if da * db < 0:
                cut.append(a + (b - a) * (da / (da - db)) + axis * level)
        if len(cut) < 2:
            return None
        return min(cut, key=lambda x: x @ side), max(cut, key=lambda x: x @ side)
    probe = [c for c in (cut_at(v) for v in np.linspace(s.min(), s.max(), 22)[1:-1]) if c]
    width = np.median([np.linalg.norm(hi - lo) for lo, hi in probe])   # typical, not widest: a wide shoulder made 3 rungs
    n = max(3, int(round(np.ptp(s) / max(width / across, 1.0))))
    rungs = []
    for level in np.linspace(s.min(), s.max(), n + 1)[1:-1]:
        c = cut_at(level)
        if c:
            lo, hi = c
            rungs.append([lo + (hi - lo) * j / across for j in range(across + 1)])
    rails = [[r[j] for r in rungs] for j in range(across + 1)]
    return rungs, rails


def ring(outline):
    p = resample(outline, 48, closed=True)[:-1]
    c = p.mean(axis=0)
    loops = [list(c + (p - c) * k) + [c + (p[0] - c) * k] for k in RING_LOOPS]
    spokes = [[c + (p[i] - c) * RING_LOOPS[0], c + (p[i] - c) * RING_LOOPS[-1]] for i in range(0, len(p), len(p) // RING_SPOKES)]
    return loops, spokes


def ribbon(line):
    p = resample(line, max(6, len(line) // 6))
    d = np.gradient(p, axis=0)
    nrm = np.column_stack([-d[:, 1], d[:, 0]]) / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
    rows = [p + nrm * RIBBON_PX * k for k in (-1, 0, 1)]
    return [list(r) for r in rows], [[r[i] for r in rows] for i in range(len(p))]


def imagine(breed_id, view, strokes):
    photo = Image.open(os.path.join(IMAGES, breed_id, f"{view}.png")).convert("RGBA")
    wire = Image.new("RGBA", photo.size, (0, 0, 0, 0))
    order = ["body", "neck", "head", "tail", "leg", "ear", "mouth", "nose", "eye"]
    # far to near: by part, and legs by how low their paw sits (lower in the picture = nearer the camera)
    depth = lambda st: (order.index(st["part"]) if st["part"] in order else 0, max(p[1] for p in st["points"]))
    counts = {}
    for st in sorted(strokes, key=depth):
        part, pts = st["part"], st["points"]
        if len(pts) < 4:
            continue
        if part not in SEE_THROUGH:                 # a nearer part hides the lines already drawn under it
            cover = Image.new("L", photo.size, 0)
            ImageDraw.Draw(cover).polygon([tuple(q) for q in pts], fill=255)
            alpha = np.array(wire)[:, :, 3]
            alpha[np.array(cover) > 0] = 0
            wire.putalpha(Image.fromarray(alpha))
        d = ImageDraw.Draw(wire)
        kind = LAYOUT.get(part, 3)
        if kind == "ring":
            a, b = ring(pts)
        elif kind == "ribbon":
            a, b = ribbon(pts)
        elif part in AXIS:
            a, b = sliced(pts, kind, AXIS[part])
            a = a + [list(resample(pts, 120, closed=True))]           # the outline itself closes the grid
        else:
            a, b = tube(pts, kind)
        col = COLOURS.get(part, (255, 255, 255))
        for seg in list(a) + list(b):
            d.line([tuple(q) for q in seg], fill=col + (235,), width=2)
        counts[part] = counts.get(part, 0) + max(len(a) - 1, 0) * max(len(b) - 1, 0)
    out = os.path.join(IMAGES, breed_id, "imagined")
    os.makedirs(out, exist_ok=True)
    wire.save(os.path.join(out, f"{view}_wire.png"))
    shown = photo.copy()
    shown.alpha_composite(Image.eval(wire, lambda v: v))
    shown.convert("RGB").save(os.path.join(out, f"{view}.png"))
    return counts


def main(argv):
    breed_id, views = argv[0], argv[1:]
    drawing = json.load(open(os.path.join(IMAGES, breed_id, "drawing.json")))
    for view in views or [v for v in drawing if not v.startswith("_") and drawing[v]]:
        print(f"{breed_id}/{view}: quads per part {imagine(breed_id, view, drawing[view])}")


if __name__ == "__main__":
    main(sys.argv[1:])
