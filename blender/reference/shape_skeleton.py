"""A dog's shape skeleton from the owner's drawn outlines: chains of points through the middle of each part, each point with
a side thickness (from the side outline) and a width (from the front outline at the same height), in mm.

build_from_skeleton.py turns it into an all-quad body with Blender's Skin modifier (the owner, 2026-12-17: "build from
scratch to make it look good"). Pure: numpy only, the outline helpers come from imagine_topology.

  python blender/reference/shape_skeleton.py <id> <width_mm> <length_mm> <height_mm>
Writes images/<id>/imagined/skeleton.json: {"verts": [[x, y, z, r_side, r_width]], "edges": [[i, j]]}. Axes as the cages:
x the dog's left, -y forward, z up, 0 at the ground. Sizes come from the owner's cage (true size).
Trap: the side photo and the front photo have different scales; each is mapped onto the cage's height on its own, so a
height in one view finds the same height in the other.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from imagine_topology import IMAGES, at_share, sides   # noqa: E402

STEP_MM = 16.0          # one skeleton point (a ring of the body) every this many mm along a chain
EAR_HALF_MM = 3.0       # an ear is a flap: this half-thick across


def spans(outline, y):
    """(min x, max x) of a closed outline's crossings with the horizontal line at image height y, or None."""
    p = np.asarray(outline, float)
    q = np.roll(p, -1, axis=0)
    xs = [a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) for a, b in zip(p, q) if (a[1] - y) * (b[1] - y) < 0]
    return (min(xs), max(xs)) if len(xs) >= 2 else None


def vspan(outline, x):
    """(top y, bottom y) of a closed outline at image column x, or None."""
    s = spans(np.asarray(outline, float)[:, ::-1], x)
    return s


def midline(outline, root_px, n):
    """n points through the middle of a part outline from the end nearest root_px, with the half-thickness at each."""
    a, b = sides(outline)
    t = np.linspace(0, 1, 201)
    pa, pb = at_share(a, t), at_share(b, t)
    mid, half = 0.5 * (pa + pb), 0.5 * np.linalg.norm(pa - pb, axis=1)
    if np.linalg.norm(mid[-1] - root_px) < np.linalg.norm(mid[0] - root_px):
        mid, half = mid[::-1], half[::-1]
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(mid, axis=0), axis=1))])
    s = np.linspace(0, d[-1], n)
    return np.column_stack([np.interp(s, d, mid[:, 0]), np.interp(s, d, mid[:, 1])]), np.interp(s, d, half)


def build(drawing, marks, size):
    width_mm, length_mm, height_mm = size
    side, front = drawing["side"], drawing["front"]
    sp = np.concatenate([np.asarray(s["points"], float) for s in side])
    fp = np.concatenate([np.asarray(s["points"], float) for s in front])
    s_mm = length_mm / np.ptp(sp[:, 0])                     # side: px -> mm, fitted on length
    f_mm = height_mm / np.ptp(fp[:, 1])                     # front: px -> mm, fitted on height
    sx0, sy1, fy1 = sp[:, 0].min(), sp[:, 1].max(), fp[:, 1].max()
    mid = float(marks["front"]["nose"][0])
    to_yz = lambda p: (-length_mm / 2 + (p[0] - sx0) * s_mm, (sy1 - p[1]) * s_mm)
    front_y = lambda z: fy1 - z / f_mm                       # the front photo's row at height z (mm)
    part = lambda view, name: [s["points"] for s in drawing[view] if s["part"] == name]

    def width(name, z, leg=None):
        """Half-width (mm) of a part at height z from the front outline: the dog's left half (image right of the nose)."""
        best = 0.0
        for o in (leg if leg is not None else part("front", name)):
            sp_ = spans(o, front_y(z))
            if sp_:
                best = max(best, (sp_[1] - sp_[0]) / 2 * f_mm if leg is not None else (sp_[1] - mid) * f_mm)
        return best

    verts, edges = [], []

    def chain(points_yz, r_side, r_width, xs=None):
        start = len(verts)
        for k, ((y, z), rs, rw) in enumerate(zip(points_yz, r_side, r_width)):
            verts.append([0.0 if xs is None else xs[k], y, z, rs, rw])
            if k:
                edges.append([start + k - 1, start + k])
        return list(range(start, len(verts)))

    def join(i, others):
        j = min(others, key=lambda o: np.linalg.norm(np.subtract(verts[o][:3], verts[i][:3])))
        edges.append([i, j])

    # body: vertical slices along its length
    body = part("side", "body")[0]
    bx = np.asarray(body, float)[:, 0]
    n = max(4, int(np.ptp(bx) * s_mm / STEP_MM))
    cols = np.linspace(bx.min() + 0.04 * np.ptp(bx), bx.max() - 0.04 * np.ptp(bx), n)
    pts, rs, rw = [], [], []
    for x in cols:
        v = vspan(body, x)
        if not v:
            continue
        y, z = to_yz((x, (v[0] + v[1]) / 2))
        pts.append((y, z)), rs.append((v[1] - v[0]) / 2 * s_mm), rw.append(max(width("body", z), 10.0))
    body_ids = chain(pts, rs, rw)

    def part_chain(name, root_px, joins_to, lateral=None):
        out = []
        for o in part("side", name):
            length = sum(np.linalg.norm(np.diff(np.asarray(o, float), axis=0), axis=1)) / 2 * s_mm
            mpx, half = midline(o, np.asarray(root_px, float), max(3, int(length / STEP_MM)))
            pts = [to_yz(p) for p in mpx]
            r_w = [lateral(z, h * s_mm) for (y, z), h in zip(pts, half)]
            ids = chain(pts, half * s_mm, r_w)
            join(ids[0], joins_to)
            out += ids
        return out

    sm = marks["side"]
    neck_ids = part_chain("neck", sm["withers"], body_ids, lambda z, h: max(width("neck", z), 0.6 * h))
    head_ids = part_chain("head", sm["neck_base"], neck_ids, lambda z, h: max(width("head", z), 0.5 * h))
    part_chain("tail", sm["tail_root"], body_ids, lambda z, h: h)

    # legs and ears: the dog's left, then mirrored
    fronts = [o for o in part("front", "leg") if np.mean(np.asarray(o)[:, 0]) > mid]
    near_front, near_hind = sorted(fronts, key=lambda o: -np.asarray(o)[:, 1].max())[:2]   # nearer the camera: lower
    for leg_side, leg_front in zip(sorted(part("side", "leg"), key=lambda o: np.mean(np.asarray(o)[:, 0])), (near_front, near_hind)):
        o = np.asarray(leg_side, float)
        top, bottom = o[:, 1].min() + 0.12 * np.ptp(o[:, 1]), o[:, 1].max() - 0.02 * np.ptp(o[:, 1])
        rows = np.linspace(top, bottom, max(4, int((bottom - top) * s_mm / STEP_MM)))
        pts, rs, rw, xs = [], [], [], []
        for y in rows:
            h = spans(o, y)
            f = spans(leg_front, front_y(to_yz((0, y))[1]))
            if not h or not f:
                continue
            yy, z = to_yz(((h[0] + h[1]) / 2, y))
            pts.append((yy, z)), rs.append((h[1] - h[0]) / 2 * s_mm)
            rw.append((f[1] - f[0]) / 2 * f_mm), xs.append(((f[0] + f[1]) / 2 - mid) * f_mm)
        for sign in (1, -1):
            ids = chain(pts, rs, rw, [sign * x for x in xs])
            join(ids[0], body_ids)
    ear_root = np.mean([sm["ear_root_front.L"], sm["ear_root_back.L"]], axis=0)
    for o in part("side", "ear"):
        length = sum(np.linalg.norm(np.diff(np.asarray(o, float), axis=0), axis=1)) / 2 * s_mm
        mpx, half = midline(o, ear_root, max(3, int(length / STEP_MM)))
        pts = [to_yz(p) for p in mpx]
        for sign in (1, -1):
            xs = [sign * (width("head", z) + EAR_HALF_MM) for y, z in pts]
            ids = chain(pts, half * s_mm, [EAR_HALF_MM] * len(pts), xs)
            join(ids[0], head_ids)
    return {"verts": [[round(float(v), 2) for v in row] for row in verts], "edges": edges}


def main(argv):
    breed, size = argv[0], tuple(float(v) for v in argv[1:4])
    drawing = json.load(open(os.path.join(IMAGES, breed, "drawing.json")))
    marks = json.load(open(os.path.join(IMAGES, breed, "landmarks.json")))
    sk = build(drawing, marks, size)
    out = os.path.join(IMAGES, breed, "imagined", "skeleton.json")
    json.dump(sk, open(out, "w"))
    print(f"{breed}: {len(sk['verts'])} skeleton points, {len(sk['edges'])} links -> {out}")


if __name__ == "__main__":
    main(sys.argv[1:])
