"""RETOPO RAW DOG - spike D-RETOPO-RAW-1: a guided, part-wise quad cage of a breed's RAW Hunyuan dog, judged against
every photo that has a solved camera. One topology table (TOPO) builds every breed, so body, legs and tail share
vertex ids across dogs; each part follows the raw dog only where the raw is trusted (TRUST).

  B = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup
  B --python blender/retopo_raw_dog.py -- <breed-id>            (one Blender job; writes .tmp/dogbuild/retopo/<id>_solved.blend,
                                                                   <id>_solved.json and the sheet's tiles)
  python blender/retopo_raw_dog.py --compose <breed-id>          (plain Python + PIL: the sheet <id>_solved.jpg, <= 1600 px)

Steps (one function each):
  1. cameras: photo_fit.solve_camera per photo with landmarks, on the RAW dog's landmarks (rig + raw), then FROZEN:
     the raw and the result are judged with the same cameras (IoU vs masks.npz, landmark error).
  2. torso: TOPO's stations on the spine (x = 0), 24-vertex rings cast from the spine and kept only where the hit is
     nearest a torso bone (the raw's fused armpit and groin are left to the neighbours); a leg hole of 3 x 2 cells
     per leg; the rump closed by a 4 x 8 grid holding the tail's 2 x 2 hole.  Ring 0 IS the head's neck rim.
  3. legs: 10-vertex rings on the K9 bone chain, three loops round elbow, wrist, knee and hock, a paw capped by a
     3 x 2 grid; the first ring bridged to the leg hole (all quads), its directions taken from the hole.
  4. tail: the PHOTO's tail line (side camera, x = 0), 8-vertex rings sized from the centred raw where it agrees,
     a 2 x 2 cap (no slit).
  5. head: a finished head cage (the breed's D-HEAD-TMPL fit, else the Labrador's placed by the rig similarity),
     its built ears dropped; its neck rim is ring 0.  Not judged here (D-HEAD-TMPL).
  6. ears: the catalogue ear (socket_ear.seat_ear) on a 12-vertex hole grown in the head at the photo's ear root.
  7. fit: solve_cage (the SUBDIVIDED body and legs onto the raw, trusted parts only; D-RETOPO-RAW-1e), then photo_fit.fit (the outlines), mirrored.
  8. gates per part (body, legs, tail, ears): quads, open edges, crossings, distance to the raw; the dog: symmetry,
     watertight, ear count, faces; IoU and landmark error per view for the raw and for the result.
Traps:
  - Catmull-Clark keeps the cage's vertices first and in order: the fit and the landmarks read cage vertex i at
    subdivided index i.
  - A ray cast from the spine at the shoulder runs down the leg and leaves it at the paw: a torso hit is kept only
    when its nearest bone is a torso bone, else the radius is interpolated from the ring's kept neighbours.
  - Leg ring directions come from the hole and are carried down by parallel transport; projecting the hole onto a
    paw ring (whose axis is level) folds every direction onto one.
  - photo_fit.fit gets the frozen raw cameras (cams=): re-solving them from the cage's own landmarks each round let
    the side views drift (IoU fell on every side view). Other callers keep the default re-solve.
"""
import json
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, ".tmp", "dogbuild", "retopo")
PREP = os.path.join(ROOT, ".tmp", "dogbuild", "prep-mm.blend")
TMPL = os.path.join(ROOT, ".tmp", "dogbuild", "breeds", "{}_tmpl_r2.blend")       # D-HEAD-TMPL's fitted head, when the breed has one
LAB = os.path.join(ROOT, ".tmp", "dogbuild", "earprint", "labrador_r2q.blend")   # the Labrador's finished head cage
PHOTOS = os.path.join(HERE, "reference", "images")

# ---- the frozen topology: the same table builds every breed (ids of body, legs and tail are equal across dogs) ----
TOPO_VERSION = 3   # v3 (D-RETOPO-RAW-1e): legs 10 -> 12 round (hole 2 x 4 cells, 5 rings), mid-bone rings on every leg; torso rings 12 -> 20 tried and dropped (see DECISIONS)
# v2 (D-RETOPO-RAW-1b): hind "thigh" rings (the thigh was a missing span), free torso rings 5 -> 7 (the sagging belly)
TOPO = {
    "torsoRing": 24,                      # = the head cage's neck rim (k9_r1_neck_ring): k 0 top middle, 1..11 the dog's left, 12 bottom
    "torso": [("free", 3), ("front", 5), ("free", 8), ("hind", 5), ("free", 1), ("rump", 1)],   # after ring 0 (the neck rim)
    "legCols": (8, 10),                   # the leg hole: torso columns 8..10 (two cells) over the 5 'front' / 'hind' rings (3 + 3 + ... see legRing)
    "legRing": 12,                        # = the hole's rim: 2 x (4 rows + 2 columns); 3 x 3 cells (columns 7..10) crossed 279 times built, 4 x 2 cells 34
    # b1 / b2 = a share of the bone after the chain's point 1 / 2 (the forearm / shin, the pastern): the mid-bone volume loops
    "front": [("elbow", -1), ("elbow", 0), ("elbow", 1), ("b1", 0.3), ("b1", 0.5), ("b1", 0.7), ("wrist", -1), ("wrist", 0), ("wrist", 1),
              ("b2", 0.5), ("paw", 0.0), ("paw", 0.22), ("paw", 0.45), ("paw", 0.62), ("paw", 0.8)],
    "hind": [("thigh", 0.25), ("thigh", 0.4), ("thigh", 0.55), ("thigh", 0.7), ("knee", -1), ("knee", 0), ("knee", 1), ("b1", 0.3), ("b1", 0.5), ("b1", 0.7),
             ("hock", -1), ("hock", 0), ("hock", 1), ("b2", 0.5), ("paw", 0.0), ("paw", 0.22), ("paw", 0.45), ("paw", 0.62), ("paw", 0.8)],
    "pawCap": (4, 2),                     # grid cells closing a 12-ring
    "rumpCap": (4, 8),                    # grid cells closing the 24-ring; the tail hole is cells i 1..2, j 1..2
    "tailRing": 8,
    "tail": [0.22, 0.37, 0.52, 0.66, 0.8, 0.93],   # shares of the photo tail line; the first clear of the rump (0.1 sat inside it: 110 crossings)
    "tailCap": (2, 2),
    "earRing": 12,                        # socket_ear.RING (D-SOCKET-1)
}
PART = {"body": 0, "head": 1, "earL": 2, "earR": 3, "eyes": 4, "legs": 5, "tail": 6}   # face attribute k9_r1_piece
# Where the raw is trusted (D-REMESH-1, D-HEAD-TMPL): snapped to it, fitted to it, its distance gated; else built
# from the skeleton and the photos and its raw distance ignored.
TRUST = {"body": "raw (rays from the spine, torso-bone hits only)", "legs": "raw (rays from the bone chain, own-leg hits only)",
         "tail": "photo line; raw radius only where a hit is near the line (the raw tail leans, D-REMESH-1)",
         "ears": "catalogue ear (the raw ear is fused to the cheek, D-REMESH-1)", "head": "D-HEAD-TMPL head cage (not judged here)"}
TAIL_MIRROR = [2, 1, 0, 7, 6, 5, 4, 3]   # the tail hole's rim order (rump grid cells i 1..2): index j mirrors to TAIL_MIRROR[j]
MITER_FLOOR = 0.35
JOINT_GAP = 0.18        # a joint's outer loops: this share of the shorter bone beside it, either side
BEND_R = 0.02           # the radius a joint's outer loops must clear at a bend, share of height (see joint_gap)
LEG_TURN = 0.05         # leg ring planes: the chain's tangent averaged over +- this share of the height
LEG_STEP = 0.015        # least spacing of leg rings, share of the dog's height
HOLE_ROW = {"front": 0.048, "hind": 0.06}   # leg hole row spacing, share of the torso's length
THREE_DEG = 38          # the three-quarter shot's turn from the side view toward the nose
SOLVE_ROUNDS, SOLVE_STEP, SOLVE_STOP, SOLVE_SMOOTH = 25, 0.012, 1.0, 2   # solve_cage: rounds at most, step cap (share of height), p95 residual (mm) to stop at, smoothing passes
CLAMP_EARS = False     # clamp_ears tried (D-RETOPO-RAW-1b): Great Dane ear crossings 0 -> 120, so off until the clamp keeps the ear's folds
SHRINK, SHRINK_FLOOR = 0.94, 0.45   # untangle_parts: a stalled ring shrinks this much a round, to this share of its size
UNTANGLE_ROUNDS = 300    # untangle_parts: smoothing rounds at most
TAIL_R = (0.035, 0.012)  # tail radius at root and tip when the raw gives none, share of height
TAIL_REACH = 2.5        # a tail ray's hit is kept within this many default radii of the line
TORSO_BONES = ("pelvis", "spine.", "neck.", "scapula.")
LEGS = {("L", "f"): ("upper_arm.L", "forearm.L", "front_pastern.L", "front_paw.L"),
        ("L", "h"): ("thigh.L", "shin.L", "hind_pastern.L", "hind_paw.L")}
JOINTS = {"thigh": 0, "elbow": 1, "wrist": 2, "knee": 1, "hock": 2, "paw": 3, "b1": 1, "b2": 2}   # chain point index (0 = chain root)


pf_ = None   # photo_fit, loaded by main() (the leg and tail sizing project through its cameras)


def load(name, path):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- small geometry (numpy only)
def unit(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-12)


def polyline_at(pts, s, win=3.0):
    """(point, unit tangent) at arc length s along the polyline pts (n, 3); the tangent averaged over +-win mm."""
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])

    def at(x):
        x = np.clip(x, 0, cum[-1])
        i = min(int(np.searchsorted(cum, x, side="right") - 1), len(seg) - 1)
        return pts[i] + (pts[i + 1] - pts[i]) * (x - cum[i]) / max(seg[i], 1e-9)
    return at(s), unit(at(s + win) - at(s - win))


def arc_of(pts, p):
    """Arc length along the polyline of its point nearest p."""
    best, acc = (np.inf, 0.0), 0.0
    for a, b in zip(pts[:-1], pts[1:]):
        L = np.linalg.norm(b - a)
        t = np.clip((p - a) @ (b - a) / max(L * L, 1e-9), 0, 1)
        d = np.linalg.norm(a + t * (b - a) - p)
        if d < best[0]:
            best = (d, acc + t * L)
        acc += L
    return best[1]


def seg_dist(P, A, B):
    """(n, m) distances of points P to segments A->B."""
    AB = B - A
    t = np.clip(np.einsum("nmk,mk->nm", P[:, None] - A[None], AB) / np.maximum((AB * AB).sum(1), 1e-9), 0, 1)
    return np.linalg.norm(P[:, None] - (A[None] + t[..., None] * AB[None]), axis=2)


def transport(dirs, a0, a1):
    """Directions turned by the least rotation taking axis a0 to a1 (parallel transport), re-projected off a1."""
    v = np.cross(a0, a1)
    c = float(a0 @ a1)
    if np.linalg.norm(v) < 1e-9:
        out = dirs
    else:
        K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
        out = dirs @ (np.eye(3) + K + K @ K / (1 + c)).T
    out = out - np.outer(out @ a1, a1)
    return out / np.linalg.norm(out, axis=1, keepdims=True)


def coons(ring, w, h):
    """Grid (w+1, h+1) points closing a ring of 2(w+h) points: top i 0..w = ring[0..w], right j = ring[w..w+h],
    bottom i w..0 = ring[w+h..2w+h], left j h..0 = ring[2w+h..2(w+h)]. Returns {(i, j): point} and {(i, j): ring index}."""
    n = 2 * (w + h)
    on = {}
    for i in range(w + 1):
        on[(i, 0)] = i
        on[(w - i, h)] = w + h + i
    for j in range(h + 1):
        on[(w, j)] = w + j
        on[(0, h - j)] = (2 * w + h + j) % n
    P = {}
    for i in range(w + 1):
        for j in range(h + 1):
            if (i, j) in on:
                P[(i, j)] = ring[on[(i, j)]]
                continue
            u, v = i / w, j / h
            T, B = ring[on[(i, 0)]], ring[on[(i, h)]]
            L, R = ring[on[(0, j)]], ring[on[(w, j)]]
            c = (1 - u) * (1 - v) * ring[on[(0, 0)]] + u * (1 - v) * ring[on[(w, 0)]] + u * v * ring[on[(w, h)]] + (1 - u) * v * ring[on[(0, h)]]
            P[(i, j)] = (1 - v) * T + v * B + (1 - u) * L + u * R - c
    return P, on


class Cage:
    """A growing quad cage: points, quads, a part per quad, named vertex groups. One job: bookkeeping."""
    def __init__(self):
        self.pts, self.quads, self.part, self.groups = [], [], [], {}

    def add(self, points):
        i0 = len(self.pts)
        self.pts.extend(np.asarray(points, float).reshape(-1, 3))
        return np.arange(i0, len(self.pts))

    def quad(self, ids, part):
        self.quads.append([int(i) for i in ids])
        self.part.append(PART[part])

    def bridge(self, a, b, part, skip=()):
        """Quads between two equal loops a, b (closed); faces k in `skip` left out (a hole)."""
        n = len(a)
        for k in range(n):
            if k not in skip:
                self.quad((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]), part)

    def grid(self, P, ids_on, ring_ids, w, h, part, hole=()):
        """The cap grid: ring vertices reused, interior ones added (except those inside the hole cells). Returns {(i,j): id}."""
        ids = {}
        for key in sorted(P):
            if key in ids_on:
                ids[key] = ring_ids[ids_on[key]]
        inner = [k for k in sorted(P) if k not in ids and not all((k[0] - a, k[1] - b) in hole for a in (0, 1) for b in (0, 1))]
        for k, i in zip(inner, self.add([P[k] for k in inner])):
            ids[k] = i
        for i in range(w):
            for j in range(h):
                if (i, j) not in hole:
                    self.quad((ids[(i, j)], ids[(i + 1, j)], ids[(i + 1, j + 1)], ids[(i, j + 1)]), part)
        return ids


# ---------------------------------------------------------------- Blender side
def bones_of(rig):
    """{name: (head, tail)} in world mm."""
    mw = np.array(rig.matrix_world)
    to = lambda v: (mw @ np.array([*v, 1.0]))[:3]
    return {b.name: (to(b.head_local), to(b.tail_local)) for b in rig.data.bones}


def bone_classes(bones):
    """Segments and a part label per segment ('torso', 'L.f', 'R.h', ..., 'head'), for the hit test."""
    A, B, lab = [], [], []
    for n, (h, t) in bones.items():
        if n.startswith(TORSO_BONES):
            c = "torso"
        elif n.startswith(("head", "snout", "jaw")):
            c = "head"
        else:
            c = next((f"{s}.{k}" for (_, k), chain in LEGS.items() for s in "LR"
                      if n in [b[:-1] + s for b in chain]), None)
        if c:
            A.append(h); B.append(t); lab.append(c)
    return np.array(A), np.array(B), np.array(lab)


def raw_tree(raw):
    from mathutils.bvhtree import BVHTree
    me = raw.data
    me.calc_loop_triangles()
    mw = raw.matrix_world
    pts = np.array([(mw @ v.co)[:] for v in me.vertices])
    tris = np.array([t.vertices[:] for t in me.loop_triangles])
    return BVHTree.FromPolygons([tuple(p) for p in pts], tris.tolist()), pts, tris


def cast(tree, origin, dirs, reach):
    """Hit points (n, 3) of rays from origin along dirs (NaN where missed within reach)."""
    from mathutils import Vector
    out = np.full((len(dirs), 3), np.nan)
    for k, d in enumerate(dirs):
        hit = tree.ray_cast(Vector(origin), Vector(d), reach)
        if hit[0] is not None:
            out[k] = hit[0][:]
    return out


def keep_radii(origin, dirs, hits, ok, fallback):
    """Ring points: kept hits, others at the radius interpolated round the ring from the kept ones (fallback: none kept)."""
    n = len(dirs)
    r = np.linalg.norm(hits - origin, axis=1)
    good = ok & np.isfinite(r)
    if not good.any():
        r = np.full(n, fallback)
    else:
        k = np.nonzero(good)[0]
        for i in np.nonzero(~good)[0]:
            a = k[np.argmin((i - k) % n)]            # nearest kept before (cyclic)
            b = k[np.argmin((k - i) % n)]            # nearest kept after
            da, db = (i - a) % n, (b - i) % n
            r[i] = r[a] if da + db == 0 else (r[a] * db + r[b] * da) / (da + db)
    return origin + dirs * r[:, None]


def column(tree, y, H):
    """(top z, belly z) of the raw on the middle line x = 0 at station y (None where a cast misses): one ray down from
    above, one up from below."""
    from mathutils import Vector
    top = tree.ray_cast(Vector((0, y, 3 * H)), Vector((0, 0, -1)), 5 * H)[0]
    bot = tree.ray_cast(Vector((0, y, -H)), Vector((0, 0, 1)), 5 * H)[0]
    return (top[2] if top else None), (bot[2] if bot else None)


def recentre(tree, c, H):
    """A torso ring's centre moved to the middle of the raw's depth at its station (z only, at most 0.25 H), only when the
    rig's spine is outside the middle 60 % of it (beagle: untouched; moving every centre made 179 body crossings). A spine
    that sits at the surface (the Pomeranian's fur: 12 of 24 rays missed, hits 0.1 mm away) collapsed the ring."""
    top, bot = column(tree, c[1], H)
    if top is None or bot is None or top <= bot or bot + 0.2 * (top - bot) <= c[2] <= top - 0.2 * (top - bot):
        return c                                    # inside the middle 60 % of the raw's depth: good as it is
    out = np.array(c, float)
    out[2] = c[2] + np.clip(0.5 * (top + bot) - c[2], -0.25 * H, 0.25 * H)
    return out


def photo_extent(pf, cam, mask, c, d, cap):
    """(behind, ahead) mm the photo's silhouette reaches from point c along direction d (pixel march in the frozen camera;
    None when c is not on the mask or d points into the camera). Capped at `cap` mm."""
    R, sc, t = cam
    uv = pf.project(cam, np.array([c, c + d * 10.0]))
    step = uv[1] - uv[0]
    if np.linalg.norm(step) < 1e-6:
        return None
    step = step / np.linalg.norm(step)
    rows, cols = mask.shape
    inside = lambda q: 0 <= q[0] < cols and 0 <= q[1] < rows and mask[int(q[1]), int(q[0])]
    if not inside(uv[0]):
        return None
    out = []
    for sgn in (-1, 1):
        n = 0
        while n < cap * sc and inside(uv[0] + sgn * step * (n + 1)):
            n += 1
        out.append(n / sc)
    return out[0], out[1]


def size_to_photo(pf, ring, c, view, axis, lim=(0.6, 1.6), shift=0.4):
    """The ring's extent along `axis` (a unit vector) made the photo's: its range [lo, hi] mapped onto the silhouette's
    range through c in that view, the width kept within `lim` x and the move within `shift` x of the ring's own width
    (the leg's own side only: a silhouette that merges with the body or the other leg is clamped, not followed).
    Returns (ring, width ratio or 1)."""
    if view is None:
        return ring, 1.0
    ext = photo_extent(pf, view[0], view[1], c, axis, view[2])
    if ext is None:
        return ring, 1.0
    a = (ring - c) @ axis
    w0 = a.max() - a.min()
    if w0 < 1e-6:
        return ring, 1.0
    w1 = np.clip(sum(ext), lim[0] * w0, lim[1] * w0)
    mid1 = np.clip(0.5 * (ext[1] - ext[0]), -shift * w0, shift * w0)
    lo = mid1 - 0.5 * w1
    a1 = lo + (a - a.min()) / w0 * w1
    return ring + np.outer(a1 - a, axis), w1 / w0


def classify(points, segs):
    A, B, lab = segs
    return lab[np.argmin(seg_dist(points, A, B), axis=1)]


def ring_dirs(t, n):
    """n directions round axis t: k 0 the 'up' (z off t), increasing toward +x (the dog's left)."""
    up = unit(np.array([0, 0, 1.0]) - t[2] * t)
    side = unit(np.cross(t, up))
    side = side if side[0] > 0 else -side
    th = 2 * np.pi * np.arange(n) / n
    return np.cos(th)[:, None] * up + np.sin(th)[:, None] * side


def mirror_ring24(p):
    """A 24-ring made exactly symmetric: the left half (k 0..12, middles on x = 0) mirrored onto k 13..23."""
    p = p.copy()
    p[[0, 12], 0] = 0.0
    for k in range(1, 12):
        p[24 - k] = p[k] * (-1, 1, 1)
    return p


def build_torso(cage, ring0, path, bones, segs, tree, H):
    """Torso rings (ring 0 = the head's neck rim ids) to the rump cap with the tail hole. Returns rings (list of id
    arrays), the leg holes {'f': ids, 'h': ids} (left), and the tail hole ids (8, in cap order)."""
    L = arc_of(path, path[-1])
    elbow = bones["upper_arm.L"][1] * (0, 1, 1)
    thigh = (0.6 * bones["thigh.L"][0] + 0.4 * bones["thigh.L"][1]) * (0, 1, 1)
    centre = {"front": arc_of(path, elbow), "hind": arc_of(path, thigh)}
    marks, kinds = [0.0], ["neck"]
    plan = []
    for kind, n in TOPO["torso"]:
        if kind in ("front", "hind"):
            d = HOLE_ROW[kind] * L
            plan.append((kind, [centre[kind] + (i - 0.5 * (n - 1)) * d for i in range(n)]))
        elif kind == "rump":
            plan.append((kind, [L]))
        else:
            plan.append((kind, n))
    for i, (kind, v) in enumerate(plan):            # free stations evenly between their fixed neighbours
        if isinstance(v, list):
            marks += v; kinds += [kind] * len(v)
            continue
        nxt = plan[i + 1][1][0]
        a = marks[-1]
        marks += [a + (nxt - a) * (k + 1) / (v + 1) for k in range(v)]; kinds += ["free"] * v
    rings = [np.asarray(ring0)]
    for s, kind in zip(marks[1:], kinds[1:]):
        c, t = polyline_at(path, s)
        c = recentre(tree, c, H)
        dirs = ring_dirs(t, TOPO["torsoRing"])
        hits = cast(tree, c, dirs, H)
        ok = np.isfinite(hits[:, 0])
        ok[ok] = classify(hits[ok], segs) == "torso"
        pts = keep_radii(c, dirs, hits, ok, 0.15 * H)
        rings.append(cage.add(mirror_ring24(pts)))
    # quads: hole cells skipped on both sides (left cells 8, 9; right 14, 15)
    c0, c1 = TOPO["legCols"]
    holes = {}
    for leg in ("front", "hind"):
        r = [i for i, k in enumerate(kinds) if k == leg]
        holes[leg] = r
    for i in range(len(rings) - 1):
        skip = ()
        for leg, r in holes.items():
            if r[0] <= i < r[-1]:
                skip = tuple(range(c0, c1)) + tuple(range(24 - c1, 24 - c0))
        cage.bridge(rings[i], rings[i + 1], "body", skip)
    loops = {}
    for leg, r in holes.items():
        a, b = r[0], r[-1]
        loop = [rings[a][k] for k in range(c0, c1 + 1)] + [rings[j][c1] for j in range(a + 1, b)] + \
               [rings[b][k] for k in range(c1, c0 - 1, -1)] + [rings[j][c0] for j in range(b - 1, a, -1)]
        loops[leg[0]] = np.array(loop)
    # rump cap: grid over the last ring, rotated so the top edge is centred on k 0
    w, h = TOPO["rumpCap"]
    last = rings[-1]
    order = np.roll(np.arange(24), w // 2)          # ring index 0 of the cap = torso k -w/2
    ring_pts = np.array(cage.pts)[last[order]]
    P, on = coons(ring_pts, w, h)
    rc, rt = polyline_at(path, L)
    span = np.linalg.norm(ring_pts - ring_pts.mean(0), axis=1).mean()
    for key in P:                                    # interior points: cast from the rump centre, bulged backward
        if key not in on:
            d = unit(P[key] - rc + rt * span * (1 - 2 * abs(key[0] / w - 0.5)) * (1 - abs(2 * key[1] / h - 1)) + rt * 0.3 * span)
            hit = cast(tree, rc, [d], H)[0]
            ball = rc + d * span                     # a raw hit far from the plain bulge (the tail's root, fur) is not used: it folded the cap
            P[key] = hit if np.isfinite(hit[0]) and classify(hit[None], segs)[0] == "torso" and np.linalg.norm(hit - ball) < 0.5 * span else ball
            if key[0] == w // 2:
                P[key][0] = 0.0
    for key in list(P):                              # exact mirror: column i <-> w - i
        if key[0] > w // 2 and key not in on:
            P[key] = P[(w - key[0], key[1])] * (-1, 1, 1)
    hole = {(1, 1), (2, 1), (1, 2), (2, 2)}
    ids = cage.grid(P, on, last[order], w, h, "body", hole)
    tail_loop = np.array([ids[k] for k in ((1, 1), (2, 1), (3, 1), (3, 2), (3, 3), (2, 3), (1, 3), (1, 2))])
    return rings, loops, tail_loop, {"torsoLengthMm": round(float(L), 1), "stations": [round(float(s), 1) for s in marks]}


def miter(rings, centres, axes, floor=None):
    floor = MITER_FLOOR if floor is None else floor
    """Neighbouring rings kept on their own side of the plane between them (normal = the two axes' bisector, through the
    midpoint of their centres): where a tube bends, the inner side of a ring thicker than the spacing runs through its
    neighbour's (the knee and hock loops crossed). A ring with points over the plane is scaled toward its centre, at most to
    `floor` of its radius. Edits `rings` in place."""
    for k in range(len(rings) - 1):
        n = unit(axes[k] + axes[k + 1])
        m = 0.5 * (centres[k] + centres[k + 1])
        eps = 0.1 * np.linalg.norm(centres[k + 1] - centres[k])
        for j, sgn in ((k, 1), (k + 1, -1)):
            d = rings[j] - centres[j]
            slack = sgn * (m - centres[j]) @ n - eps                  # how far the centre is from the plane, on its side
            reach = sgn * (d @ n)                                       # how far each point goes toward the plane
            t = np.where(reach > slack, np.maximum(slack / np.maximum(reach, 1e-9), floor), 1.0)
            rings[j] = centres[j] + d * t.min()               # the whole ring scaled: per-point cuts twisted the quads (1084 leg crossings)


def build_tube(cage, hole, centres, axes, part, tree, accept, reach, fallback, mirror=None, size=None, rim=0.5, fused=None):
    """Rings along centres/axes, each cast from its centre in the hole's directions (parallel-transported); the first
    bridged to the hole, the rest to each other. `accept(hits, centre)` -> bool per hit. `mirror` (a midline tube): the
    ring index each index mirrors to, the ring made exactly symmetric. `size(k, ring points, centre, dirs)` -> ring points (the photo outlines' say on size
    and place). The first ring is half the hole's own rim shape (projected on its plane): a ring much smaller than the
    hole folded the bridge (the shared cause of the front-leg, rump and tail-root crossings). Returns the ring id arrays."""
    hp = np.array(cage.pts)[hole]
    d0 = hp - centres[0]
    d0 = d0 - np.outer(d0 @ axes[0], axes[0])
    # the hole's ORDER and turning sense only, at even angles: a long flank hole projected on a leg's plane puts
    # every direction near +-y and the tube comes out a blade
    e1 = unit(d0[0])
    e2 = np.cross(axes[0], e1)
    th = np.arctan2(d0 @ e2, d0 @ e1)
    sense = np.sign(np.sum((np.diff(np.append(th, th[0])) + np.pi) % (2 * np.pi) - np.pi)) or 1.0
    ang = sense * 2 * np.pi * np.arange(len(hole)) / len(hole)
    dirs = np.cos(ang)[:, None] * e1 + np.sin(ang)[:, None] * e2
    rings, prev, r_prev, made = [], axes[0], fallback, []
    for c, a in zip(centres, axes):
        dirs = transport(dirs, prev, a)
        prev = a
        hits = cast(tree, c, dirs, reach)
        ok = np.isfinite(hits[:, 0])
        ok[ok] = accept(hits[ok], c)
        p = keep_radii(c, dirs, hits, ok, r_prev)
        if size is not None:
            p = size(len(made), p, c, dirs, a)
        if not made:
            p = (1 - rim) * p + rim * (hp - np.outer((hp - c) @ a, a))
        if mirror is not None:
            p = 0.5 * (p + p[mirror] * (-1, 1, 1))
        r_prev = float(np.median(np.linalg.norm(p - c, axis=1)))
        made.append(p)
    if fused is not None:                          # rings inside the torso's silhouette (thigh, shoulder): the raw there is the body's
        flags = [fused(c) for c in centres]       # fused flank, its hits jump from ring to ring and twist the quads (169 crossings):
        m = next((k for k in range(1, len(made)) if not flags[k]), None)     # blend ring 0's shape into the first free ring's
        if m:
            d0, dm = made[0] - centres[0], made[m] - centres[m]
            for k in range(1, m):
                t = k / m
                made[k] = centres[k] + (1 - t) * d0 + t * dm
    miter(made, centres, axes)
    rings = [cage.add(p) for p in made]
    cage.bridge(hole, rings[0], part)
    for a, b in zip(rings[:-1], rings[1:]):
        cage.bridge(a, b, part)
    return rings


def cap_tube(cage, ring, axis, wh, part):
    """Closes the tube's last ring by a w x h grid, the interior pushed out along the axis by half the ring's radius."""
    w, h = wh
    rp = np.array(cage.pts)[ring]
    c = rp.mean(0)
    P, on = coons(rp, w, h)
    r = np.linalg.norm(rp - c, axis=1).mean()
    for k in P:
        if k not in on:
            P[k] = P[k] + axis * 0.5 * r
    return cage.grid(P, on, ring, w, h, part)


def leg_chain(bones, side, kind):
    names = [n[:-1] + side for n in LEGS[("L", kind)]]
    return np.array([bones[names[0]][0]] + [bones[n][1] for n in names])


def joint_gap(chain, i, H):
    """Distance of a joint's outer loops from the joint: JOINT_GAP of the shorter bone, but at least BEND_R x tan(half the
    bend) so the loops' planes meet beyond the tube's radius (a sharp knee with 18 mm gaps put the neighbouring rings
    through each other); at most 0.45 of the shorter bone. A straight joint keeps JOINT_GAP."""
    a, b = unit(chain[i] - chain[i - 1]), unit(chain[i + 1] - chain[i])
    bend = np.arccos(np.clip(a @ b, -1, 1))
    short = min(np.linalg.norm(chain[i] - chain[i - 1]), np.linalg.norm(chain[i + 1] - chain[i]))
    return float(np.clip(BEND_R * H * np.tan(min(bend, 2.6) / 2), JOINT_GAP * short, 0.45 * short))


def build_leg(cage, hole, bones, kind, tree, segs, H, ph=None):
    """Left leg `kind` ('f' / 'h') from its hole: TOPO's joint loops on the bone chain, the first ring below the hole."""
    chain = leg_chain(bones, "L", kind)
    seg = np.linalg.norm(np.diff(chain, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    plan = TOPO["front" if kind == "f" else "hind"]
    s = []
    for joint, off in plan:
        i = JOINTS[joint]
        if joint in ("paw", "thigh", "b1", "b2"):  # a share of the bone itself (the hind thigh: hip -> knee)
            s.append(cum[i] + off * seg[i])
        else:
            s.append(cum[i] + off * joint_gap(chain, i, H))
    hc = np.array(cage.pts)[hole].mean(0)
    below = next((x for x in np.linspace(0, cum[-1], 400) if polyline_at(chain, x)[0][2] < hc[2] - 0.02 * H), 0.0)
    for i in range(len(s)):                          # frozen count: squeeze rings under the hole rather than drop them
        s[i] = max(s[i], below + i * LEG_STEP * H, s[i - 1] + LEG_STEP * H if i else -np.inf)
    s = np.minimum(s, cum[-1] - 0.02 * H)
    # ring planes on a tangent averaged over LEG_TURN x height: planes square to each bone cross at a bent hock
    at = [polyline_at(chain, x, LEG_TURN * H) for x in s]
    own = f"L.{kind}"
    accept = lambda p, c: (classify(p, segs) == own) & (np.linalg.norm(p - c, axis=1) < 0.12 * H)
    ex, ey = np.array([1.0, 0, 0]), np.array([0, 1.0, 0])

    def size(k, p, c, dirs, a):
        """Below the belly the leg's own silhouette: y from the side photo; x from the front photo (front legs; the hind legs
        are hidden there, so their x follows the y ratio). Above the belly (the thigh, the shoulder) the raw alone."""
        if ph is None or c[2] > column(tree, c[1], H)[1] - 0.01 * H:
            return p
        p, r = size_to_photo(pf_, p, c, ph["side"], ey)
        if kind == "f":
            p, _r = size_to_photo(pf_, p, c, ph["front"], ex)
        else:
            p = c + (p - c) * np.array([r, 1, 1])
        return p
    rings = build_tube(cage, hole, np.array([a[0] for a in at]), np.array([a[1] for a in at]), "legs", tree, accept, 0.12 * H, 0.03 * H,
                       size=size, rim=1.0, fused=lambda c: c[2] > column(tree, c[1], H)[1] - 0.01 * H)
    cap_tube(cage, rings[-1], at[-1][1], TOPO["pawCap"], "legs")
    return rings


def build_tail(cage, hole, root, tip, tree, H, ph=None):
    """Tail rings on the photo's line root -> tip (x = 0); hits kept within TAIL_REACH default radii of the line."""
    root = np.array(cage.pts)[hole].mean(0)        # the line starts AT the rump's hole (the photo's root sat off it: skewed bridge, 51 crossings)
    axis = unit(tip - root)
    L = np.linalg.norm(tip - root)
    cs = np.array([root + f * L * axis for f in TOPO["tail"]])
    r0 = lambda c: H * (TAIL_R[0] + (TAIL_R[1] - TAIL_R[0]) * ((c - root) @ axis) / L)
    accept = lambda p, c: np.linalg.norm(p - c, axis=1) < TAIL_REACH * r0(c)
    perp = unit(np.array([0, -axis[2], axis[1]]))

    def size(k, p, c, dirs, a):
        """The tail's radius and centre line from the side photo (the raw tail leans and carries the fur): a circle."""
        ext = photo_extent(pf_, ph["side"][0], ph["side"][1], c, perp, ph["side"][2]) if ph else None
        if ext is None:
            return p
        r = np.clip(0.5 * sum(ext), 0.5 * r0(c), 6 * r0(c))
        c = c + perp * (np.clip(0.5 * (ext[1] - ext[0]), -r, r) if k else 0.0)
        return c + dirs * r
    rings = build_tube(cage, hole, cs, np.repeat(axis[None], len(cs), 0), "tail", tree, accept, TAIL_REACH * TAIL_R[0] * H, TAIL_R[0] * H,
                       mirror=TAIL_MIRROR, size=size)
    cap_tube(cage, rings[-1], axis, TOPO["tailCap"], "tail")
    return rings


def head_source(bpy, breed_id, name, bones):
    """(head points, head quads, eye quads, ring ids, vertex groups {name: {id: w}}, source note) from the breed's
    D-HEAD-TMPL file, else the Labrador's cage moved by the similarity of the rigs' head bones."""
    path = TMPL.format(breed_id)
    fh = load("fit_head_template", "fit_head_template.py")
    if os.path.exists(path):
        objs, src = [f"{name}_r2", f"{name}_r1"], "D-HEAD-TMPL fit"
    else:
        path, objs, src = LAB, ["Labrador_r2", "Labrador_r1", "Labrador_rig"], "Labrador cage, rig similarity"
    with bpy.data.libraries.load(path, link=False) as (_s, dst):
        dst.objects = objs
    obj, r1 = dst.objects[0], dst.objects[1]
    me = obj.data
    pts = np.array([v.co[:] for v in me.vertices])
    quads = np.array([p.vertices[:] for p in me.polygons])
    piece = np.array([d.value for d in me.attributes["k9_r1_piece"].data])
    ring = np.array(json.loads(r1["k9_r1_neck_ring"]))
    if len(objs) == 3:
        lb = bones_of(dst.objects[2])
        keys = ["neck.02", "head", "snout", "eye.L", "ear.01.L"]
        sp = np.array([lb[k][0] for k in keys] + [lb[k][1] for k in keys])
        dp = np.array([bones[k][0] for k in keys] + [bones[k][1] for k in keys])
        sp = np.vstack([sp, sp * (-1, 1, 1)]); dp = np.vstack([dp, dp * (-1, 1, 1)])
        s, R, t = fh.similarity(sp, dp)
        pts = s * pts @ R.T + t
        src += f" (scale {s:.3f})"
    groups = {}
    for g in obj.vertex_groups:
        groups[g.name] = {}
    names = {g.index: g.name for g in obj.vertex_groups}
    for v in me.vertices:
        for e in v.groups:
            groups[names[e.group]][v.index] = e.weight
    out = (pts, quads[piece == 1], quads[piece == 4], ring, groups, src, len(quads[np.isin(piece, (2, 3))]))
    for o in dst.objects:
        bpy.data.objects.remove(o)
    return out


def add_head(cage, ring0_ids, head):
    """The head's skin and eyes into the cage; its neck rim mapped onto ring 0. Returns {source id: cage id}, eye ids."""
    pts, hq, eq, ring, groups, _src, _n = head
    used = np.unique(np.concatenate([hq.ravel(), eq.ravel()]))
    idmap = dict(zip(ring.tolist(), np.asarray(ring0_ids).tolist()))
    rest = [i for i in used.tolist() if i not in idmap]
    idmap.update(zip(rest, cage.add(pts[rest]).tolist()))
    for q in hq:
        cage.quad([idmap[i] for i in q], "head")
    for q in eq:
        cage.quad([idmap[i] for i in q], "eyes")
    for g, ws in groups.items():
        cage.groups[g] = {idmap[i]: w for i, w in ws.items() if i in idmap}
    return idmap


def grow_socket(cage, seat, banned):
    """Head faces (part head, x > 0, not touching `banned` ids) grown from the face nearest `seat` in distance order
    until the region is a disk whose rim is TOPO earRing vertices. Returns (face indices, rim loop ids)."""
    pts = np.array(cage.pts)
    Q = np.array(cage.quads)
    part = np.array(cage.part)
    cent = pts[Q].mean(1)
    cand = np.nonzero((part == PART["head"]) & (cent[:, 0] > 2) & ~np.isin(Q, list(banned)).any(1))[0]
    # z counted half: the region grows tall, like D-SOCKET-1's 2 x 4 patch the catalogue ear is built on
    order = cand[np.argsort(np.linalg.norm((cent[cand] - seat) * (1, 1, 0.5), axis=1))]
    region, edge_of = [order[0]], {}
    for f in cand:
        for k in range(4):
            edge_of.setdefault(tuple(sorted((Q[f][k], Q[f][(k + 1) % 4]))), []).append(f)
    for _ in range(40):
        cnt = {}
        for f in region:
            for k in range(4):
                e = tuple(sorted((Q[f][k], Q[f][(k + 1) % 4])))
                cnt[e] = cnt.get(e, 0) + 1
        rim = [e for e, c in cnt.items() if c == 1]
        V = {v for f in region for v in Q[f]}
        if len(rim) == TOPO["earRing"] and len(V) - len(cnt) + len(region) == 1:
            nxt = {}
            for a, b in rim:
                nxt.setdefault(a, []).append(b); nxt.setdefault(b, []).append(a)
            if all(len(v) == 2 for v in nxt.values()):
                loop = [rim[0][0]]
                while len(loop) < len(rim):
                    loop.append(next(n for n in nxt[loop[-1]] if len(loop) < 2 or n != loop[-2]))
                return region, loop
        touching = {g for e in rim for g in edge_of.get(e, []) if g not in region}
        nxt_f = next((f for f in order if f in touching), None)
        if nxt_f is None:
            break
        region.append(nxt_f)
    raise SystemExit("retopo_raw_dog: no 12-vertex disk at the ear root")


def add_ears(cage, so, part_id, seat, length, skin, mirror_of):
    """The catalogue ear, left on the grown socket and its mirror on the right. Returns (ear ids per side, rim per side, scale)."""
    banned = {i for g, ws in cage.groups.items() if g.startswith(("lid.", "eye.", "eyeball.")) for i in ws}
    region, loop = grow_socket(cage, seat, banned)
    pts = np.array(cage.pts)
    ring = so.order_ring(np.array(loop), pts)
    verts, quads, scale = so.seat_ear(part_id, pts[ring], skin, length)
    Q = np.array(cage.quads)
    fkey = {frozenset(q): i for i, q in enumerate(Q.tolist())}
    mregion = [fkey[frozenset(mirror_of[v] for v in Q[f])] for f in region]
    drop = set(region) | set(mregion)
    keep = [i for i in range(len(Q)) if i not in drop]
    cage.quads = [cage.quads[i] for i in keep]
    cage.part = [cage.part[i] for i in keep]
    out, rims = {}, {}
    for side, flip, rim in (("L", 1, ring), ("R", -1, np.array([mirror_of[v] for v in ring]))):
        ids = cage.add(verts * (flip, 1, 1))
        for q in quads:
            q = [rim[-v - 1] if v < 0 else ids[v] for v in q]
            cage.quad(q if flip > 0 else q[::-1], "ear" + side)
        out[side], rims[side] = ids, rim
    return out, rims, scale


def ear_thickness(sub, tris, sp, nrm):
    """Thickness at the subdivided left ear's points: a ray inward along -normal onto the ear itself (the print rule's metric,
    shared by the gate and thicken_ears). Returns the hits' thicknesses (points whose ray hits nothing are not counted)."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    ear = np.isin(sp, (PART["earL"],))
    t = tris[np.isin(sp[tris], (PART["earL"],)).all(1)]
    bvh = BVHTree.FromPolygons([tuple(p) for p in sub], t.tolist())
    th = [h[3] for h in (bvh.ray_cast(Vector(p - n * 0.01), Vector(-n), 100) for p, n in zip(sub[ear], nrm[ear])) if h[0] is not None]
    return np.array(th)


def thicken_ears(bpy, rh, obj, ear_ids, mirror, need, rounds=10):
    """The ear inflated along its own (subdivided, outward) normals until it passes the print rule (`ear_thickness` p5 >=
    need): both sheets of the thin solid move apart, the rim only swells. A vertex whose normal runs into the head
    moves at most 0.4 of that gap, so the ear never enters the head (the catalogue ear sits on the skull) and thickening
    costs no crossing with it. The normals are those of the start (a re-measured normal turns on a folded ear). Returns
    the p5 thickness per round. A round that adds an ear crossing is undone and ends the thickening (the folded catalogue
    ear of the long drop ears: thin but whole beats thick and torn)."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    cuts = lambda: rh.crossings(*evaluated(bpy, obj)[:3], {"e": (PART["earL"],)})["e"]
    c0 = cuts()
    base = np.array([v.co[:] for v in obj.data.vertices])
    sub, tris, sp, nrm = evaluated(bpy, obj)
    n0 = nrm[ear_ids]
    ht = tris[np.isin(sp[tris], (PART["head"],)).all(1)]
    head = BVHTree.FromPolygons([tuple(p) for p in sub], ht.tolist())
    gap = np.array([(lambda h: h[3] if h[0] is not None else np.inf)(head.ray_cast(Vector(p + n * 0.01), Vector(n), 200)) for p, n in zip(sub[ear_ids], n0)])
    seen, prev = [], base
    for r in range(rounds + 1):
        sub, tris, sp, nrm = evaluated(bpy, obj)
        th = ear_thickness(sub, tris, sp, nrm)
        seen.append(round(float(np.percentile(th, 5)), 2) if len(th) else 0.0)
        if r == rounds or seen[-1] >= need * 1.02:
            break
        cage = base.copy()
        cage[ear_ids] += np.minimum((r + 1) * 0.3 * need, 0.4 * gap)[:, None] * n0
        set_points(obj, 0.5 * (cage + cage[mirror] * (-1, 1, 1)))
        if cuts() > c0:
            set_points(obj, 0.5 * (prev + prev[mirror] * (-1, 1, 1)))
            break
        prev = cage
    return seen


def clamp_ears(obj, ear_ids, root, mirror, views, cams, rounds=8, step=0.08, grow=8):
    """Ear cage vertices whose projection leaves the photo's silhouette (grown `grow` px) in any view are pulled toward the ear's
    root by `step` of the way, round after round: the catalogue ear's tip curled under the jaw, outside every outline.
    Returns how many were moved at all."""
    moved = np.zeros(len(ear_ids), bool)
    grown = {}
    for v, d in views.items():
        m = d["mask"].copy()
        for _ in range(grow):
            m = m | np.roll(m, 1, 0) | np.roll(m, -1, 0) | np.roll(m, 1, 1) | np.roll(m, -1, 1)
        grown[v] = m
    for _ in range(rounds):
        cage = np.array([v.co[:] for v in obj.data.vertices])
        out = np.zeros(len(ear_ids), bool)
        for v, m in grown.items():
            uv = np.rint(pf_.project(cams[v], cage[ear_ids])).astype(int)
            ok = (uv[:, 0] >= 0) & (uv[:, 0] < m.shape[1]) & (uv[:, 1] >= 0) & (uv[:, 1] < m.shape[0])
            inside = np.zeros(len(ear_ids), bool)
            inside[ok] = m[uv[ok, 1], uv[ok, 0]]
            out |= ~inside
        if not out.any():
            break
        moved |= out
        cage[ear_ids[out]] += step * (root - cage[ear_ids[out]])
        set_points(obj, 0.5 * (cage + cage[mirror] * (-1, 1, 1)))
    return int(moved.sum())


def untangle_parts(bpy, rh, obj, movable, nb, mirror, rounds=UNTANGLE_ROUNDS, rings=()):
    """Where the subdivided body, legs or tail cross themselves, the movable cage vertices nearest the crossing and
    their neighbours take their neighbours' mean, mirrored, round after round (retopo_head.untangle does the head's
    pieces only). When smoothing stalls (no gain in 4 rounds: a tube thicker than the bend it turns in, which a mean cannot
    undo), each ring in `rings` (cage id arrays, both sides) that holds a crossing vertex shrinks toward its centre by
    SHRINK, to SHRINK_FLOOR of its size at most. Returns the crossings per round."""
    from mathutils.kdtree import KDTree
    seen = []
    mov = np.zeros(len(nb), bool)
    mov[movable] = True
    left = np.ones(len(rings))                       # each ring's remaining share of the shrink budget
    for _ in range(rounds):
        sub, tris, sp, _n = evaluated(bpy, obj)
        bad = np.unique(rh.crossing_vertices(sub, tris, sp, (PART["body"], PART["legs"], PART["tail"])))
        seen.append(int(len(bad)))
        if not len(bad):
            break
        cage = np.array([v.co[:] for v in obj.data.vertices])
        kd = KDTree(len(cage))
        for i, q in enumerate(cage):
            kd.insert(q, i)
        kd.balance()
        hit = {kd.find(sub[i])[1] for i in bad}
        hit |= {n for v in hit for n in nb[v]}
        hit |= {n for v in hit for n in nb[v]}            # two rings out: one left the fold's far side crossing
        ids = np.array([v for v in hit if mov[v]])
        if not len(ids):
            break
        if len(seen) > 4 and seen[-1] >= seen[-5]:
            for k, r in enumerate(rings):
                if left[k] > SHRINK_FLOOR and hit & set(r.tolist()):
                    c = cage[r].mean(0)
                    cage[r] = c + SHRINK * (cage[r] - c)
                    left[k] *= SHRINK
        for lam in (0.5, -0.53):                     # Taubin: a plain mean shrank the legs to sticks
            mean = np.array([cage[list(nb[v])].mean(0) for v in ids])
            cage[ids] = cage[ids] + lam * (mean - cage[ids])
        set_points(obj, 0.5 * (cage + cage[mirror] * (-1, 1, 1)))
    return seen


def crossing_cells(bpy, rh, obj, cell=25.0, top=6):
    """Where the dog's body, legs and tail cut themselves: the busiest `cell`-mm cells {'y,z,side': pairs} (a debugging aid
    kept in the report: it found the shared causes of D-RETOPO-RAW-1b)."""
    sub, tris, sp, _n = evaluated(bpy, obj)
    out = {}
    for name, code in (("body", PART["body"]), ("legs", PART["legs"]), ("tail", PART["tail"])):
        t = tris[np.isin(sp[tris], (code,)).all(1)]
        from mathutils.bvhtree import BVHTree
        tree = BVHTree.FromPolygons([tuple(p) for p in sub], t.tolist())
        sets = [set(x) for x in t.tolist()]
        cnt = {}
        for i, j in tree.overlap(tree):
            if i < j and not sets[i] & sets[j]:
                c = sub[t[i]].mean(0)
                k = f"{name} y{int(round(c[1] / cell) * cell)} z{int(round(c[2] / cell) * cell)} x{'+' if c[0] > 0 else '-'}"
                cnt[k] = cnt.get(k, 0) + 1
        out.update(dict(sorted(cnt.items(), key=lambda kv: -kv[1])[:top]))
    return out


def compact(cage):
    """Drops vertices no quad uses (hole interiors), renumbering everything in order. Returns the old->new map."""
    used = np.unique(np.array(cage.quads))
    new = -np.ones(len(cage.pts), int)
    new[used] = np.arange(len(used))
    cage.pts = [cage.pts[i] for i in used]
    cage.quads = [[int(new[i]) for i in q] for q in cage.quads]
    cage.groups = {g: {int(new[i]): w for i, w in ws.items() if new[i] >= 0} for g, ws in cage.groups.items()}
    return new


def to_object(bpy, cage, name, coll):
    """Mesh object: quads, k9_r1_piece per face, the vertex groups, normals made consistent outward, Subdivision (defaults, 2)."""
    import bmesh
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in cage.pts], [], cage.quads)
    me.update()
    a = me.attributes.new("k9_r1_piece", "INT", "FACE")
    a.data.foreach_set("value", np.array(cage.part, np.int32))
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    obj = bpy.data.objects.new(name, me)
    coll.objects.link(obj)
    for g, ws in cage.groups.items():
        vg = obj.vertex_groups.new(name=g)
        for i, w in ws.items():
            vg.add([int(i)], float(w), "REPLACE")
    md = obj.modifiers.new("Subdivision", "SUBSURF")
    md.levels = md.render_levels = 2
    return obj


def evaluated(bpy, obj):
    """(points, tris, part per point) of the subdivided object (cage vertices first)."""
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    me.calc_loop_triangles()
    pts = np.array([v.co[:] for v in me.vertices])
    nrm = np.array([v.normal[:] for v in me.vertices])
    tris = np.array([t.vertices[:] for t in me.loop_triangles])
    fp = np.array([d.value for d in me.attributes["k9_r1_piece"].data])
    part = np.zeros(len(pts), int)
    for f, p in zip(me.polygons, fp):
        part[list(f.vertices)] = p
    ev.to_mesh_clear()
    return pts, tris, part, nrm


def set_points(obj, pts):
    obj.data.vertices.foreach_set("co", np.asarray(pts, float).ravel())
    obj.data.update()


def solve_cage(bpy, rh, obj, ids, cls, tree_pts, segs, mirror, E, deg, nb, H, target=None, rounds=SOLVE_ROUNDS):
    """Solves the cage so that the SUBDIVIDED surface lands on the raw. Catmull-Clark pulls the limit surface inside its
    cage, so a cage snapped onto the raw shrinks the dog (D-RETOPO-RAW-1e). Each round: the subdivided position of cage
    vertex i (Blender keeps the cage's vertices first: sub[i]) -> the nearest raw point of its bone class -> the residual
    along the subdivided normal, smoothed over the cage neighbours (SOLVE_SMOOTH passes), capped at SOLVE_STEP x height, added
    to the cage vertex, mirrored. Where the step makes the body, legs or tail cross themselves (the raw's fused armpit and
    groin pull a thin tube's two sides through each other: the unguarded version took the Beagle's legs from 34 to 2600
    crossings), the cage vertices at the crossing and their neighbours go back to where they were and are FROZEN for the
    rest of the solve. `target` (a point per cage vertex): aim there instead of at the raw (the photo fit's own
    outline, see main). Stops at p95 residual (mm) < SOLVE_STOP or after `rounds`. E = directed cage edges (a, b), deg = their
    count per vertex, nb = neighbour lists. Returns {"p95Mm": per round, "frozen": the vertices left where they were}."""
    from mathutils.kdtree import KDTree
    kd = KDTree(len(tree_pts))
    for i, p in enumerate(tree_pts):
        kd.insert(p, i)
    kd.balance()
    raw_cls = classify(tree_pts, segs)
    parts = (PART["body"], PART["legs"], PART["tail"])
    hist, frozen = [], np.zeros(len(nb), bool)
    put = lambda c: set_points(obj, 0.5 * (c + c[mirror] * (-1, 1, 1)))
    for _ in range(rounds):
        sub, _t, _p, nrm = evaluated(bpy, obj)
        cage = np.array([v.co[:] for v in obj.data.vertices])
        r = np.zeros_like(cage)
        for i, c in zip(ids, cls):
            hits = [h for h in kd.find_n(sub[i], 12) if raw_cls[h[1]] == c] if target is None else [(target[i], 0)]
            if hits and not frozen[i]:
                r[i] = ((np.array(hits[0][0]) - sub[i]) @ nrm[i]) * nrm[i]
        live = ids[~frozen[ids]]
        hist.append(round(float(np.percentile(np.linalg.norm(r[live], axis=1), 95)), 2) if len(live) else 0.0)
        if hist[-1] < SOLVE_STOP:
            break
        for _p in range(SOLVE_SMOOTH):                # a lone vertex's residual folded its quads: smooth the displacement field
            sm = np.zeros_like(r)
            np.add.at(sm, E[:, 0], r[E[:, 1]])
            r = 0.5 * r + 0.5 * sm / deg[:, None]
        r *= np.minimum(1.0, SOLVE_STEP * H / np.maximum(np.linalg.norm(r, axis=1, keepdims=True), 1e-9))
        r[frozen] = 0.0
        before, now = cage, cage + r
        for _pass in range(3):                        # undo and freeze what crosses, until nothing does (or 3 tries)
            put(now)
            sub, tris, sp, _n = evaluated(bpy, obj)
            bad = np.unique(rh.crossing_vertices(sub, tris, sp, parts))
            if not len(bad):
                break
            ck = KDTree(len(now))
            for i, q in enumerate(now):
                ck.insert(q, i)
            ck.balance()
            hit = {ck.find(sub[i])[1] for i in bad}
            hit |= {n for v in hit for n in nb[v]}
            hit = np.array(sorted(hit))
            hit = np.concatenate([hit, mirror[hit]])
            now = now.copy()
            now[hit] = before[hit]
            frozen[hit] = True
    return {"p95Mm": hist, "frozen": int(frozen.sum())}


# ---------------------------------------------------------------- landmarks and cameras
def raw_landmarks(raw_pts, bones):
    """3-D landmarks of the raw dog for the camera solve: the face and ears from the rig, the paws from the rig's paw
    bones, nose and withers from the raw's middle line. The tail is left out: the raw tail is not trusted."""
    mid = raw_pts[np.abs(raw_pts[:, 0]) < 4]
    head_z = bones["head"][0][2]
    out = {"nose": mid[mid[:, 2] > 0.8 * head_z][np.argmin(mid[mid[:, 2] > 0.8 * head_z][:, 1])]}
    wy = bones["spine.04"][0][1]
    near = mid[np.abs(mid[:, 1] - wy) < 15]
    out["withers"] = near[np.argmax(near[:, 2])]
    for s, f in (("L", 1), ("R", -1)):
        m = lambda p: np.asarray(p) * (f, 1, 1)
        out[f"eye.{s}"] = m(bones["eye.L"][0])
        out[f"ear_root_front.{s}"] = m(bones["ear.01.L"][0])
        out[f"ear_tip.{s}"] = m(bones["ear.03.L"][1])
        for leg, b in (("front", "front_paw.L"), ("hind", "hind_paw.L")):
            out[f"paw.{leg}.{s}"] = m(0.5 * (bones[b][0] + bones[b][1]) * (1, 1, 0.5))
    return out


def judge(pf, views, cams, pts, tris, marks):
    """{view: iou, landmarkMm, drawn} with the frozen cameras."""
    out = {}
    for view, v in views.items():
        drawn = pf.raster(cams[view], pts, tris, v["mask"].shape)
        names = [n for n in v["marks"] if n in marks]
        err = np.linalg.norm(pf.project(cams[view], np.array([marks[n] for n in names])) - np.array([v["marks"][n] for n in names]), axis=1)
        out[view] = {"iou": round(float((drawn & v["mask"]).sum() / max((drawn | v["mask"]).sum(), 1)), 3),
                     "landmarkMm": round(float(err.mean() / cams[view][1]), 1), "drawn": drawn}
    return out


def photo_on_midline(cam, px):
    """The x = 0 point a side-view pixel shows (2 equations, y and z unknown)."""
    R, s, t = cam
    A = np.array([[s * R[0][1], s * R[0][2]], [-s * R[1][1], -s * R[1][2]]])
    y, z = np.linalg.solve(A, np.array([px[0] - t[0], px[1] - t[1]]))
    return np.array([0.0, y, z])


# ---------------------------------------------------------------- gates
def gates(bpy, rh, obj, raw_tree_, H, untrusted):
    me = obj.data
    Q = np.array([p.vertices[:] for p in me.polygons])
    part = np.array([d.value for d in me.attributes["k9_r1_piece"].data])
    pts = np.array([v.co[:] for v in me.vertices])
    sub, tris, sp, nrm = evaluated(bpy, obj)
    cnt = {}
    for q in Q.tolist():
        for a, b in zip(q, q[1:] + q[:1]):
            cnt[tuple(sorted((a, b)))] = cnt.get(tuple(sorted((a, b))), 0) + 1
    groups = {"body": (0,), "legs": (5,), "tail": (6,), "ears": (2, 3), "head": (1, 4)}
    cx = rh.crossings(sub, tris, sp, {**groups, "whole": tuple(range(7))})
    out = {"dog": {"faces": len(Q), "verts": len(pts), "quadsPct": 100.0, "openEdges": sum(c != 2 for c in cnt.values()),
                   "symmetryMm": round(float(np.abs(pts[rh.mirror_by_tree(pts, 0.05)] * (-1, 1, 1) - pts).max()), 5),
                   "crossingsWhole": cx["whole"], "earPieces": int(len({2, 3} & set(part.tolist())))}, "parts": {}}
    for name, codes in groups.items():
        fq = np.isin(part, codes)
        on = np.isin(sp, codes)
        d = np.linalg.norm(rh.nearest(raw_tree_, sub[on]) - sub[on], axis=1) if on.any() else np.zeros(1)
        open_p = sum(1 for e, c in cnt.items() if c != 2 and fq[np.nonzero(np.isin(Q, e).sum(1) == 2)[0]].any())
        row = {"faces": int(fq.sum()), "openEdges": open_p, "crossings": cx[name],
               "subsurfToRawMm": rh.stats(d) if name not in untrusted else "ignored (" + untrusted[name] + ")"}
        row["pass"] = bool(open_p == 0 and cx[name] == 0)
        out["parts"][name] = row
    if np.isin(sp, (PART["earL"],)).any():
        need = 1.2 / 80 * H
        th = ear_thickness(sub, tris, sp, nrm)
        p5 = float(np.percentile(th, 5)) if len(th) else 0.0
        out["parts"]["ears"]["thicknessMm"] = {"p5": round(p5, 2), "need": round(need, 2)}
        out["parts"]["ears"]["pass"] &= bool(p5 >= need)
    return out


# ---------------------------------------------------------------- renders for the sheet
def render_views(bpy, objs, views, cams, prefix, H):
    """Per shot (side, front from the frozen cameras; 'three' = the side camera turned THREE_DEG about the vertical, aimed at the
    dog's middle, since the three-quarter photo has no solved camera): one render per entry of `objs` {tag: [objects]}
    (photo_sheet's ortho set-up). Files: <prefix>_<shot>_<tag>.png."""
    from mathutils import Matrix
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light, sh.color_type = "STUDIO", "OBJECT"
    w = sc.world or bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = False
    w.color = (0.85, 0.85, 0.87)
    cam = bpy.data.objects.new("judge", bpy.data.cameras.new("judge"))
    cam.data.type = "ORTHO"
    sc.collection.objects.link(cam)
    sc.camera = cam
    hidden = {o: o.hide_render for o in bpy.data.objects}
    shots = {v: (cams[v], views[v]["mask"].shape) for v in ("side", "front") if v in views}
    R, s, t = cams["side"]
    rows, cols = views["side"]["mask"].shape
    d0 = R[2] * np.sign(R[2][0] or 1.0)                 # the camera on the dog's left, turned toward the nose (-y)
    d = unit(np.cos(np.radians(THREE_DEG)) * d0 + np.sin(np.radians(THREE_DEG)) * np.array([0, -1.0, 0]))
    x = unit(np.cross([0, 0, 1.0], d))
    shots["three"] = ((np.array([x, np.cross(d, x), d]), s, t), (rows, cols))
    for view, (cm, shape) in shots.items():
        R, s, t = cm
        rows, cols = shape
        sc.render.resolution_x, sc.render.resolution_y = cols * 2, rows * 2
        sc.render.resolution_percentage = 100
        if view == "three":
            middle = np.array([0.0, -0.1 * H, 0.5 * H])      # near the dog's middle (x = 0)
        else:
            middle = R[0] * (cols / 2 - t[0]) / s + R[1] * (t[1] - rows / 2) / s
        m = Matrix(np.column_stack([R[0], R[1], R[2]]).tolist()).to_4x4()
        m.translation = tuple(middle + R[2] * 3000)
        cam.matrix_world = m
        cam.data.ortho_scale, cam.data.clip_end = max(rows, cols) / s, 10000
        for tag, show in objs.items():
            for o in bpy.data.objects:
                o.hide_render = o not in show
            sc.render.filepath = f"{prefix}_{view}_{tag}.png"
            bpy.ops.render.render(write_still=True)
    for o, h in hidden.items():
        o.hide_render = h
    bpy.data.objects.remove(cam)


# ---------------------------------------------------------------- the build
def main(breed_id):
    import bpy
    sys.argv = [sys.argv[0]]
    rh = load("retopo_head", "retopo_head.py")
    so = rh.so
    pf = load("photo_fit", "photo_fit.py")
    global pf_
    pf_ = pf
    rr = load("remesh_raw_dog", "remesh_raw_dog.py")
    v2 = load("make_dog_v2", "make_dog_v2.py")
    spec = v2.BREEDS[breed_id]
    name = spec["name"]
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_homefile(filepath=os.path.join(bpy.utils.user_resource("CONFIG"), "startup.blend"), load_ui=True)
    sc = bpy.context.scene
    coll = bpy.data.collections.new(f"{name}_retopo")
    sc.collection.children.link(coll)
    with bpy.data.libraries.load(PREP, link=False) as (_s, dst):
        dst.objects = [f"{name}_target", f"{name}_rig"]
    raw, rig = dst.objects
    for o in (raw, rig):
        coll.objects.link(o)
    raw.name, rig.name = f"{name}_raw", f"{name}_rig"
    bones = bones_of(rig)
    for n in list(bones):                            # the spine forced onto x = 0; legs mirrored exactly
        if not n.endswith((".L", ".R")):
            bones[n] = tuple(p * (0, 1, 1) for p in bones[n])
        elif n.endswith(".R"):
            bones[n] = tuple(p * (-1, 1, 1) for p in bones[n[:-1] + "L"])
    segs = bone_classes(bones)
    raw_pts0 = np.array([(raw.matrix_world @ v.co)[:] for v in raw.data.vertices])
    H = float(raw_pts0[:, 2].max() - raw_pts0[:, 2].min())
    report = {"k9": "retopo-raw", "breed": breed_id, "heightMm": round(H, 1), "trust": TRUST, "topology": TOPO}

    # 1. frozen cameras on the raw's landmarks; the raw judged with them
    views = pf.load_views(breed_id)
    report["photos"] = sorted(f for f in os.listdir(os.path.join(PHOTOS, breed_id)) if f.endswith(".png"))
    report["noCamera"] = sorted(set(os.path.splitext(f)[0] for f in report["photos"]) - set(views))
    tree0, _p, tris0 = raw_tree(raw)
    marks0 = raw_landmarks(raw_pts0, bones)
    cams = {}
    for view, v in list(views.items()):              # a diverging solve (too few marks the raw's rig places well) drops the view
        try:
            cam = pf.solve_camera(view, v["marks"], marks0)
            if np.isfinite(cam[0]).all() and np.isfinite(cam[1]) and cam[1] > 0:
                cams[view] = cam
                continue
        except np.linalg.LinAlgError:
            pass
        report.setdefault("cameraFailed", []).append(view)
        del views[view]
    seen_raw = judge(pf, views, cams, raw_pts0, tris0, marks0)

    # the tail: the photo's line on the middle (side camera); the raw's lean taken out before any ray meets it
    side = views["side"]["marks"]
    t_root, t_tip = (photo_on_midline(cams["side"], side[n]) for n in ("tail_root", "tail_tip"))
    pelvis = bones["pelvis"][1]
    report["tailCentredMm"] = rr.centre_tail(raw, y0=pelvis[1] - 11, z0=pelvis[2] + 0.05 * H)
    tree, raw_pts, _t = raw_tree(raw)

    # 5 (first, for ring 0). the head cage
    head = head_source(bpy, breed_id, name, bones)
    cage = Cage()
    ring0 = cage.add(head[0][head[3]])
    # the rump station half-way from the pelvis's end to the raw's buttock (a ray straight back), not at the bone's end:
    # there it sat 30 mm behind the hind hole and its rings crossed
    back = cast(tree, bones["pelvis"][1], [np.array([0, 1.0, 0])], H)[0]
    rump = bones["pelvis"][1] + (np.array([0, 0.5 * (back[1] - bones["pelvis"][1][1]), 0]) if np.isfinite(back[0]) else 0)
    path = np.array([head[0][head[3]].mean(0) * (0, 1, 1), bones["neck.01"][0], bones["spine.04"][0], bones["spine.03"][0],
                     bones["spine.02"][0], bones["spine.01"][0], bones["pelvis"][1], rump])
    # 2-4. torso, legs, tail (left, the right mirrored by construction of the rings and the final symmetrize)
    rings, holes, tail_hole, torso_rep = build_torso(cage, ring0, path, bones, segs, tree, H)
    ph = {v: (cams[v], views[v]["mask"], 0.3 * H) for v in ("side", "front") if v in cams}
    ph = ph if "side" in ph else None
    legs = {}
    for kind, leg in (("f", "front"), ("h", "hind")):
        legs[kind] = build_leg(cage, holes[kind], bones, kind, tree, segs, H, ph and {"side": ph["side"], "front": ph.get("front")})
    n_left = len(cage.pts)
    pts_now = np.array(cage.pts)
    # the right legs: the left's points mirrored, bridged to the mirror hole (the torso rings are exact mirrors)
    kd = {tuple(np.round(p * (-1, 1, 1), 4)): i for i, p in enumerate(pts_now)}
    legs_R = {}
    for kind in ("f", "h"):
        hole_R = np.array([kd[tuple(np.round(p, 4))] for p in pts_now[holes[kind]]])
        ids_L = np.arange(legs[kind][0][0], (legs["h"][0][0] if kind == "f" else n_left))
        new = cage.add(pts_now[ids_L] * (-1, 1, 1))
        remap = dict(zip(ids_L.tolist(), new.tolist()))
        remap.update(zip(holes[kind].tolist(), hole_R.tolist()))
        nq = len(cage.quads)
        for q, p in list(zip(cage.quads, cage.part))[:nq]:
            if p == PART["legs"] and all(i in remap for i in q) and any(i in ids_L for i in q):
                cage.quad([remap[i] for i in q][::-1], "legs")
        legs_R[kind] = hole_R
    tail = build_tail(cage, tail_hole, t_root, t_tip, tree, H, ph)
    body_ids = len(cage.pts)
    for kind in ("f", "h"):
        cage.groups[f"k9.leg.L.{kind}.ring"] = {int(i): 1.0 for i in holes[kind]}
        cage.groups[f"k9.leg.R.{kind}.ring"] = {int(i): 1.0 for i in legs_R[kind]}
    cage.groups["k9.neck.ring"] = {int(i): 1.0 for i in ring0}
    cage.groups["k9.tail.ring"] = {int(i): 1.0 for i in tail_hole}

    # head into the cage, then the ears on sockets grown at the photo's ear root
    idmap = add_head(cage, ring0, head)
    report["head"] = {"source": head[5], "templateEarFacesDropped": head[6]}
    hp = np.array(cage.pts)
    head_ids = np.array(sorted(set(idmap.values()) - set(ring0.tolist())))
    mt = rh.mirror_by_tree(hp[head_ids], 0.05)
    mirror_of = dict(zip(head_ids.tolist(), head_ids[mt].tolist()))
    mirror_of.update({int(i): int(j) for i, j in zip(ring0, ring0[[(24 - k) % 24 for k in range(24)]])})
    seen0 = {v: {"cam": cams[v]} for v in cams}
    tri = pf.triangulate(views, seen0, ("ear_root_front.L", "ear_root_back.L", "ear_tip.L"))
    root = 0.5 * (tri["ear_root_front.L"] + tri.get("ear_root_back.L", tri["ear_root_front.L"]))
    tip = tri["ear_tip.L"]
    drop, across = root[2] - tip[2], np.linalg.norm((tip - root)[:2])
    length = float(drop if drop > across else np.linalg.norm(tip - root))
    tmp = Cage(); tmp.pts, tmp.quads, tmp.part = list(cage.pts), list(cage.quads), list(cage.part)
    skin_obj = to_object(bpy, tmp, "_skin", sc.collection)
    sk, _tt, skp, skn = evaluated(bpy, skin_obj)
    bpy.data.objects.remove(skin_obj)
    on = skp == PART["head"]
    ears, rims, scale = add_ears(cage, so, spec["ear"], root, length, (sk[on], skn[on]), mirror_of)
    for s in "LR":
        cage.groups[f"k9.ear.{s}.ring"] = {int(i): 1.0 for i in rims[s]}
    report["ears"] = {"part": spec["ear"], "lengthMm": round(length, 1), "scale": round(scale, 3), "rootMm": np.round(root, 1).tolist()}
    new = compact(cage)
    obj = to_object(bpy, cage, f"{name}_retopo", coll)
    obj["k9_topology"] = json.dumps(TOPO)
    obj["k9_body_vertices"] = int((new[:body_ids] >= 0).sum())     # ids below this are the frozen body, legs and tail
    pts = np.array(cage.pts)
    mirror = rh.mirror_by_tree(pts, 0.05)
    set_points(obj, 0.5 * (pts + pts[mirror] * (-1, 1, 1)))

    # 7. fit: body and legs onto the raw (own class only), then the photo outlines
    Q = np.array(cage.quads)
    part = np.array(cage.part)
    vpart = np.full(len(pts), -1)
    for q, p in zip(Q, part):
        vpart[q] = np.where(vpart[q] < 0, p, np.minimum(vpart[q], p))
    body = np.nonzero(vpart == PART["body"])[0]
    legv = np.nonzero(vpart == PART["legs"])[0]
    ids = np.concatenate([body, legv])
    cls = np.where(vpart[ids] == PART["body"], "torso", "")
    if len(legv):
        near = classify(pts[legv], segs)
        cls[len(body):] = near
    stage = lambda: rh.crossings(*evaluated(bpy, obj)[:3], {k: (PART[k],) for k in ("body", "legs", "tail", "earL")})   # per part
    report["crossingsByStage"] = {"built": stage()}

    def iou_now():          # every view's IoU of the subdivided cage now (frozen cameras): which stage loses the outline
        sb, tr = evaluated(bpy, obj)[:2]
        out = {}
        for v in views:
            d = pf.raster(cams[v], sb, tr, views[v]["mask"].shape)
            out[v] = round(float((d & views[v]["mask"]).sum() / max((d | views[v]["mask"]).sum(), 1)), 3)
        return out
    report["iouByStage"] = {"built": iou_now()}
    report["crossingsBuiltAt"] = crossing_cells(bpy, rh, obj)
    nb = [[] for _ in range(len(pts))]
    for q in Q.tolist():
        for a, b in zip(q, q[1:] + q[:1]):
            nb[a].append(b); nb[b].append(a)
    E = np.array([(a, b) for a in range(len(nb)) for b in set(nb[a])])
    deg = np.bincount(E[:, 0], minlength=len(pts))
    free = np.nonzero(np.isin(vpart, (PART["body"], PART["legs"], PART["tail"])))[0]
    free = np.setdiff1d(free, np.array(sorted(cage.groups["k9.neck.ring"])))      # the neck rim is the head's
    tubes = [new[r] for k in ("f", "h") for r in legs[k]] + [new[r] for r in tail]
    tubes = [np.array(r) for r in tubes] + [mirror[np.array(r)] for r in tubes]
    report["untangleFirst"] = untangle_parts(bpy, rh, obj, free, [set(x) for x in nb], mirror, rings=tubes)   # the solve starts from a cage that does not cross itself
    report["iouByStage"]["untangled0"] = iou_now()
    sub0 = evaluated(bpy, obj)[0]
    report["subdividedFirstIsCage"] = bool(np.abs(sub0[:len(pts)] - np.array([v.co[:] for v in obj.data.vertices])).max() < 0.2 * H)
    cap = body[pts[body, 1] > pts[new[rings[-1]], 1].mean() - 1.0]      # the rump ring and its cap (and the tail hole): the raw's fused tail root pulled them through the tail's rings
    keep_ids = np.isin(ids, cap, invert=True)
    report["solve"] = solve_cage(bpy, rh, obj, ids[keep_ids], cls[keep_ids], raw_pts, segs, mirror, E, deg, nb, H)
    report["crossingsByStage"]["solved"] = stage()
    report["iouByStage"]["solved"] = iou_now()

    def mean(p):
        z = np.zeros_like(p)
        np.add.at(z, E[:, 0], p[E[:, 1]])
        return z / deg[:, None]
    p0 = np.array([v.co[:] for v in obj.data.vertices])
    marks_ids = cage_landmarks(cage, p0, vpart, ears, rims, legs, tail, new, bones)
    keep = np.nonzero(np.isin(vpart, (PART["head"], PART["eyes"])))[0]
    outward = np.isin(vpart, (PART["legs"],))
    fitted, hist = pf.fit(views, p0, Q, mean, marks_ids, mirror, keep, H, outward=outward, cams=cams,
                          ears=[(np.array(sorted(set(new[ears[s]]))), s) for s in "LR"])
    set_points(obj, 0.5 * (fitted + fitted[mirror] * (-1, 1, 1)))
    report["photoFit"] = hist[-1] if hist else None
    # the photo fit moved the cage by its own cheap smoothing of the surface (pf.smoothed): solve again so that the SUBDIVIDED
    # surface lands where the fit saw its outline
    tgt = pf.smoothed(np.array([v.co[:] for v in obj.data.vertices]), mean)
    report["solvePhoto"] = solve_cage(bpy, rh, obj, ids[keep_ids], cls[keep_ids], raw_pts, segs, mirror, E, deg, nb, H, target=tgt)
    report["iouByStage"]["solvedPhoto"] = iou_now()
    ear_L = np.array(sorted(set(new[ears["L"]])))
    report["ears"]["clampedVerts"] = 0 if not CLAMP_EARS else clamp_ears(obj, ear_L, np.array([v.co[:] for v in obj.data.vertices])[sorted(set(new[rims["L"]]))].mean(0),
                                               mirror, views, cams)
    report["ears"]["thicknessP5Mm"] = thicken_ears(bpy, rh, obj, np.array(sorted(set(new[ears["L"]]))), mirror, 1.2 / 80 * H)
    report["crossingsByStage"]["photoFit"] = stage()
    report["iouByStage"]["photoFit"] = iou_now()
    report["untangle"] = untangle_parts(bpy, rh, obj, free, [set(x) for x in nb], mirror, rings=tubes)
    p = np.array([v.co[:] for v in obj.data.vertices])
    set_points(obj, 0.5 * (p + p[mirror] * (-1, 1, 1)))
    report["iouByStage"]["untangle"] = iou_now()
    # 8. gates and judging
    untrusted = {"ears": "catalogue ear", "tail": "raw tail leans", "head": "D-HEAD-TMPL"}
    report.update(gates(bpy, rh, obj, tree0, H, untrusted))
    sub, tris, _sp, _n = evaluated(bpy, obj)
    m_sub = {n: sub[i].mean(0) for n, i in marks_ids.items()}
    seen_res = judge(pf, views, cams, sub, tris, m_sub)
    report["views"] = {v: {"raw": {k: seen_raw[v][k] for k in ("iou", "landmarkMm")},
                           "result": {k: seen_res[v][k] for k in ("iou", "landmarkMm")}} for v in views}
    np.savez_compressed(os.path.join(OUT, f"{breed_id}_solved_drawn.npz"), **{v: seen_res[v]["drawn"] for v in views})
    # renders, the .blend
    raw.color, obj.color = (0.62, 0.7, 0.78, 1), (0.8, 0.7, 0.58, 1)
    old_objs = [None]
    old_blend = os.path.join(OUT, f"{breed_id}_retopo.blend")
    if os.path.exists(old_blend):
        with bpy.data.libraries.load(old_blend, link=False) as (_s, dst):
            dst.objects = [f"{name}_retopo"]
        old_objs = list(dst.objects)
        for o in old_objs:
            coll.objects.link(o)
            o.color = (0.8, 0.7, 0.58, 1)
    wire = bpy.data.objects.new(f"{name}_retopo_wire", obj.data)
    coll.objects.link(wire)
    wm = wire.modifiers.new("wf", "WIREFRAME")
    wm.use_replace, wm.thickness = True, 0.8
    wire.color = (0.1, 0.1, 0.12, 1)
    plain = bpy.data.objects.new(f"{name}_retopo_cage", obj.data)   # the cage without Subsurf under the wire
    coll.objects.link(plain)
    plain.color = (0.85, 0.8, 0.72, 1)
    os.makedirs(os.path.join(OUT, "_tiles"), exist_ok=True)
    old = [o for o in old_objs if o]                   # the previous result (D-RETOPO-RAW-1d's file), only to be rendered beside the new
    render_views(bpy, {"raw": [raw], "old": old, "wire": [wire, plain], "result": [obj]}, views, cams, os.path.join(OUT, "_tiles", f"{breed_id}_solved"), H)
    bpy.data.objects.remove(wire); bpy.data.objects.remove(plain)
    raw.hide_set(True); rig.hide_set(True)
    with open(os.path.join(OUT, f"{breed_id}_solved.json"), "w") as f:
        json.dump(report, f, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{breed_id}_solved.blend"), compress=True)
    print(json.dumps({k: report[k] for k in ("breed", "dog", "parts", "views")}, default=str))


def cage_landmarks(cage, pts, vpart, ears, rims, legs, tail, new, bones):
    """{photo landmark: cage vertex ids} of the built dog, the names of landmarks.json."""
    nid = lambda ids: np.array(sorted({int(new[i]) for i in np.ravel(ids) if new[i] >= 0}))
    head = np.nonzero(vpart == PART["head"])[0]
    mid = head[np.abs(pts[head, 0]) < 1e-3]
    out = {"nose": mid[[np.argmin(pts[mid, 1])]]}
    for s in "LR":
        e, r = nid(ears[s]), nid(rims[s])
        far = np.linalg.norm(pts[e] - pts[r].mean(0), axis=1)
        out[f"ear_tip.{s}"] = e[[np.argmax(far)]]
        out[f"ear_root_front.{s}"] = r[[np.argmin(pts[r, 1])]]
        out[f"ear_root_back.{s}"] = r[[np.argmax(pts[r, 1])]]
        g = cage.groups.get(f"eyeball.iris.{s}")
        if g:
            out[f"eye.{s}"] = np.array(sorted(g))
    legs_all = np.nonzero(vpart == PART["legs"])[0]
    at = {tuple(np.round(p, 3)): i for i, p in enumerate(pts)}
    for kind, leg in (("f", "front"), ("h", "hind")):
        last = nid(legs[kind][-1])
        c = pts[last].mean(0)
        paw = legs_all[(np.linalg.norm(pts[legs_all] - c, axis=1) < 1.5 * np.linalg.norm(pts[last] - c, axis=1).max()) & (pts[legs_all, 0] > 0)]
        paw = paw[pts[paw, 2] <= np.percentile(pts[paw, 2], 25)]
        out[f"paw.{leg}.L"] = paw
        out[f"paw.{leg}.R"] = np.array([at[tuple(np.round(pts[i] * (-1, 1, 1), 3))] for i in paw])
    body = np.nonzero((vpart == PART["body"]) & (np.abs(pts[:, 0]) < 1e-3))[0]
    wy = bones["spine.04"][0][1]
    near = body[np.abs(pts[body, 1] - wy) < 25]
    out["withers"] = near[[np.argmax(pts[near, 2])]]
    tv = np.nonzero(vpart == PART["tail"])[0]
    out["tail_root"] = nid(tail[0])
    out["tail_tip"] = tv[[np.argmax(np.linalg.norm(pts[tv] - pts[out["tail_root"]].mean(0), axis=1))]]
    return {k: np.atleast_1d(v).astype(int) for k, v in out.items() if len(np.atleast_1d(v))}


# ---------------------------------------------------------------- the sheet (plain Python + PIL)
def compose(breed_id):
    """<id>_solved.jpg (<= 1600 px): rows side, front, three-quarter; columns photo | raw | old result | new result | new cage wire."""
    from PIL import Image, ImageDraw
    rep = json.load(open(os.path.join(OUT, f"{breed_id}_solved.json")))
    T = 320
    cols = ["photo", "raw (Hunyuan)", "old result (1d)", "new result (solved)", "new cage wire"]
    rows = (("side", "side.png"), ("front", "front.png"), ("three", "front-34.png"))
    sheet = Image.new("RGB", (T * 5, 24 + len(rows) * (T + 20)), "white")
    dr = ImageDraw.Draw(sheet)
    for c, t in enumerate(cols):
        dr.text((c * T + 6, 6), t, fill="black")

    def fit_tile(im):
        im = im.convert("RGB"); im.thumbnail((T, T))
        bg = Image.new("RGB", (T, T), "white"); bg.paste(im, ((T - im.width) // 2, (T - im.height) // 2))
        return bg
    for r, (view, photo) in enumerate(rows):
        y = 24 + r * (T + 20)
        v = rep["views"].get(view)
        dr.text((6, y), f"{view}" + (f": IoU raw {v['raw']['iou']:.3f} / new {v['result']['iou']:.3f}" if v else ": no solved camera (photo front-34)"), fill="black")
        tiles = [Image.open(os.path.join(PHOTOS, breed_id, photo))] + \
                [Image.open(os.path.join(OUT, "_tiles", f"{breed_id}_solved_{view}_{t}.png")) for t in ("raw", "old", "result", "wire")]
        for c, im in enumerate(tiles):
            sheet.paste(fit_tile(im), (c * T, y + 16))
    sheet.thumbnail((1600, 10000))
    out = os.path.join(OUT, f"{breed_id}_solved.jpg")
    sheet.save(out, quality=88)
    print(out)


if __name__ == "__main__":
    if "--compose" in sys.argv:
        compose(sys.argv[sys.argv.index("--compose") + 1])
    else:
        main((sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["beagle"])[0])
