"""MUZZLE LOOPS - plan step R2f (DECISIONS D-MUZZLE-1): edge loops for the nose and the mouth of a retopologised head,
cut after the eyes (retopo_face.cut_eye). The R1 cage is coarse over the muzzle (the Labrador's nose pad and upper lip
are two 40 x 60 mm quads), so the owner could not find the nose and had nothing to cut the mouth along (D-MOUTH-1).
Pure rules first (numpy only, `python muzzle_loops.py` runs the selftest), Blender and photo side after them.

What it adds (everything quads, exactly mirrored, the mouth stays closed, no cut):
  - NOSE: the pad's outline and nostrils read off the head-front photo (PAD, px about the nose landmark), carried
    onto the target's skin along that photo's solved camera, as the eye is. A ring outlining the pad, loops inside it,
    a loop through each nostril, the philtrum down the middle (the midline edge chain, given its own vertices).
  - MOUTH: three loops along the flews' lower edge from corner to corner (the edge read off the target by ray
    profiles, face_cut.overhang_edge): the lip line, one above it and one below it, and columns across the muzzle
    so a band of faces between two of them can be selected and deleted along the lip line.
Method (why not Blender's loop cut): a loop cut runs the whole way round the box, through the neck into the body (141
quads for one). Here a loop is a set of MARKED EDGES (the edges a curve crosses) and every face is then cut by its marks:
2 opposite = a loop cut, 4 = a cross, 2 adjacent = 3 quads round a valence-3 vertex, none = untouched.
Odd marks (a loop that ends inside a face) are made even by `close_parity`: the shortest joins of the odd faces, a
minimum T-join. A loop therefore ends in a 3/5 pole pair, never a triangle, and never leaves the window.
Traps:
  - A quad cannot have 1 or 3 marks (the boundary would have an odd number of vertices); that is the whole reason
    for `close_parity`, and why a nose ring that ends T-shaped on another loop is refused rather than cut.
  - The R1 cage's control points stand OUTSIDE the target (the nose tip 21 mm past it): the limit surface shrinks
    onto the target. New vertices must be refitted (fit_new) or the Multires detail (6 mm reach) cannot pull the
    denser surface back in.
  - Symmetry: the closure is solved on the x > 0 half; a face next to the midline may pair across it (the sink), and
    the answer is mirrored. Solving the whole mesh broke ties differently on the two sides.
"""
import numpy as np

EPS = 1e-6
T_MIN = 0.08                    # a cut keeps this share of an edge from each end: a loop through a vertex would collapse a face


# ---------------------------------------------------------------- pure rules: curves, marks, closure, templates
def seg_cross(p, q, a, b):
    """(t along p->q, s along a->b) where the 2D segments cross strictly inside both, else None."""
    d, e = q - p, b - a
    den = d[0] * e[1] - d[1] * e[0]
    if abs(den) < 1e-12:
        return None
    w = a - p
    t, s = (w[0] * e[1] - w[1] * e[0]) / den, (w[0] * d[1] - w[1] * d[0]) / den
    return (t, s) if 0.0 < t < 1.0 and 0.0 <= s <= 1.0 else None


def edges_of(faces):
    """{frozenset edge: [face ids]} of the live faces (None = dead)."""
    out = {}
    for i, f in enumerate(faces):
        if f is not None:
            for a, b in zip(f, f[1:] + f[:1]):
                out.setdefault(frozenset((a, b)), []).append(i)
    return out


def mark_curve(co, faces, curve, project, allowed, closed=False):
    """{edge: t} for every edge of an allowed face that the 2D polyline `curve` crosses, in the projection
    `project(point) -> (u, v)`. t is the cut's place along the edge from its LOWER vertex id to its higher, held
    T_MIN from the ends. An edge the curve crosses twice is left alone (the curve is not a loop cut there)."""
    pts = np.asarray(curve, float)
    segs = list(zip(pts, np.roll(pts, -1, 0)))[:len(pts) if closed else len(pts) - 1]
    uv = {}
    out = {}
    for e, fs in edges_of(faces).items():
        if not all(f in allowed for f in fs):
            continue
        a, b = sorted(e)
        for v in (a, b):
            if v not in uv:
                uv[v] = np.asarray(project(co[v]), float)
        hits = [seg_cross(uv[a], uv[b], s0, s1) for s0, s1 in segs]
        hits = [h for h in hits if h]
        if len(hits) == 1:
            out[frozenset((a, b))] = float(np.clip(hits[0][0], T_MIN, 1 - T_MIN))
    return out


MARK_MIRROR = 0.05               # mm: the R1 cage's own mirror tolerance; a cut point farther from its mirror's is rebuilt


def mirror_marks(co, marked, tol=0.5):
    """`marked` when every marked edge's mirror is marked and cut at the mirrored point (MARK_MIRROR), else the x >= 0
    half's marks mirrored onto the other side (an edge that is its own mirror cut at 0.5). Why (D-LOOP-MIRROR): the lip
    curves' projection onto the mouth row breaks ties by the row's direction, which the mirror reverses, so a curve nearly
    along an edge cuts it and its mirror at different places (Cocker Spaniel 3.7 mm, Shiba Inu 0.5): a new vertex with no
    mirror. `tol` pairs vertices: an earlier pass's cuts are mirrored only to 0.5 mm before symmetrize_new. A set that
    already agrees is returned as it is, so a breed that cut symmetrically cuts the same."""
    pts = np.array(co)

    def flip(v):
        d = np.linalg.norm(pts - pts[v] * (-1, 1, 1), axis=1)
        j = int(d.argmin())
        return j if d[j] < tol else None

    def at(e, t):
        a, b = sorted(e)
        return pts[a] + t * (pts[b] - pts[a])
    mir = {e: frozenset(flip(v) for v in e) for e in marked}
    if all(None not in m and m in marked and np.linalg.norm(at(m, marked[m]) * (-1, 1, 1) - at(e, t)) < MARK_MIRROR
           for (e, t), m in zip(marked.items(), mir.values())):
        return marked
    out = {}
    for e, t in marked.items():
        a, b = sorted(e)
        if pts[a][0] + pts[b][0] < -EPS:              # the x < 0 half: rebuilt from its mirror
            continue
        m = mir[e]
        if None in m:
            raise ValueError("mirror_marks: a marked edge has no mirror")
        if m == e:
            out[e] = 0.5
            continue
        out[e] = t
        out[m] = t if flip(a) < flip(b) else 1.0 - t  # t runs from the lower id: the mirror's lower id may be b's mirror
    return out


def odd_faces(faces, marked):
    """Faces with an odd number of marked edges."""
    return [i for i, f in enumerate(faces) if f is not None and sum(frozenset((a, b)) in marked for a, b in zip(f, f[1:] + f[:1])) % 2]


def close_parity(co, faces, marked, allowed, mirror=True):
    """The edges to mark besides `marked` so that every face has 0, 2 or 4 marks: the minimum T-join of the odd faces
    over the faces' shared unmarked edges (only between allowed faces). Solved on the x > 0 half when `mirror`: a face
    on the midline's side may end its path on a midline edge (marking it flips the face and its mirror together); the
    half's edges are then mirrored. Returns the set of added edges (frozensets)."""
    odd = odd_faces(faces, marked)
    if not odd:
        return set()
    ed = edges_of(faces)
    cx = {i: np.mean([co[v][0] for v in faces[i]]) for i in allowed if faces[i] is not None}
    on_mid = lambda e: all(abs(co[v][0]) < EPS for v in e)
    side = (lambda i: cx[i] > EPS) if mirror else (lambda i: True)
    nbr = {i: [] for i in cx}                          # face -> [(other face or None for the sink, edge)]
    for e, fs in ed.items():
        if e in marked or not all(f in cx for f in fs) or len(fs) != 2:
            continue
        if mirror and on_mid(e):
            for f in fs:
                if side(f):
                    nbr[f].append((None, e))
        elif all(side(f) for f in fs):
            nbr[fs[0]].append((fs[1], e))
            nbr[fs[1]].append((fs[0], e))
    nodes = [i for i in odd if i in cx and side(i)]
    # BFS from each odd face: distance and the edge path to every other odd face and to the sink
    paths = {}
    for s in nodes:
        seen, todo = {s: (0, [])}, [s]
        while todo:
            f = todo.pop(0)
            for g, e in nbr[f]:
                key = g if g is not None else "sink"
                if key not in seen:
                    seen[key] = (seen[f][0] + 1, seen[f][1] + [e])
                    if g is not None:
                        todo.append(g)
        paths[s] = seen
    best = {}

    def solve(left):                                   # exact for the few odd faces a loop makes: cost, pairs
        if not left:
            return 0, []
        if left in best:
            return best[left]
        a, rest = left[0], left[1:]
        res = (1e9, None)
        if "sink" in paths[a]:
            c, p = solve(rest)
            res = (c + paths[a]["sink"][0], p + [(a, "sink")])
        for k, b in enumerate(rest):
            if b in paths[a]:
                c, p = solve(rest[:k] + rest[k + 1:])
                if c + paths[a][b][0] < res[0]:
                    res = (c + paths[a][b][0], p + [(a, b)])
        best[left] = res
        return res

    if len(nodes) > 14:
        raise ValueError(f"close_parity: {len(nodes)} odd faces, too many for the exact join")
    cost, pairs = solve(tuple(nodes))
    if pairs is None:
        raise ValueError("close_parity: an odd face has no path to another")
    added = set()
    for a, b in pairs:
        added |= set(paths[a][b][1])
    if mirror:
        ids = np.array(sorted(set(v for e in ed for v in e)))
        P = np.array([co[v] for v in ids])

        def flip(v):                                   # the cage is mirrored only to ~0.05 mm before the final symmetrize
            d = np.linalg.norm(P - co[v] * (-1, 1, 1), axis=1)
            return int(ids[d.argmin()]) if d.min() < 0.05 else None
        for e in list(added):
            m = [flip(v) for v in e]
            if None in m:
                raise ValueError("close_parity: an edge has no mirror")
            added.add(frozenset(m))
    return added


def refine(co, faces, piece, marked, mid=None):
    """Cut every face by its marked edges ({edge: t}, 0 / 2 / 4 per face; call close_parity first). New vertices are
    appended to `co`; a cut face's children are appended to `faces` / `piece` and the parent set to None. Returns
    ({edge: new vertex}, [new vertex ids], [new face ids])."""
    new_v, made, kids = {}, [], []
    for e, t in marked.items():
        a, b = sorted(e)
        co.append(co[a] + t * (co[b] - co[a]))
        new_v[e] = len(co) - 1
        made.append(new_v[e])
    centre = lambda pts: (co.append(np.mean(pts, axis=0)), made.append(len(co) - 1))[0] or len(co) - 1
    for i, f in enumerate(list(faces)):
        if f is None:
            continue
        m = [frozenset((f[k], f[(k + 1) % 4])) in new_v for k in range(4)]
        n = sum(m)
        if n == 0:
            continue
        if n % 2:
            raise ValueError(f"refine: face {i} has {n} marked edges")
        v = [new_v.get(frozenset((f[k], f[(k + 1) % 4]))) for k in range(4)]      # v[k] on the edge f[k] - f[k+1]
        if n == 4:
            c = centre([co[x] for x in v])
            out = [(f[0], v[0], c, v[3]), (v[0], f[1], v[1], c), (c, v[1], f[2], v[2]), (v[3], c, v[2], f[3])]
        elif m[0] == m[2]:                              # opposite pair: a loop cut
            out = [(f[0], v[0], v[2], f[3]), (v[0], f[1], f[2], v[2])] if m[0] else [(f[0], f[1], v[1], v[3]), (v[3], v[1], f[2], f[3])]
        else:                                           # adjacent pair, round the corner between them
            k = next(k for k in range(4) if m[k] and m[(k + 1) % 4])
            A, B, C, D = f[k], f[(k + 1) % 4], f[(k + 2) % 4], f[(k + 3) % 4]
            m1, m2 = v[k], v[(k + 1) % 4]
            c = centre([co[A], co[B], co[C], co[D]])
            out = [(A, m1, c, D), (m1, B, m2, c), (c, m2, C, D)]
        faces[i] = None
        for q in out:
            faces.append(tuple(int(x) for x in q))
            piece.append(piece[i])
            kids.append(len(faces) - 1)
    return new_v, made, kids


def inset(co, faces, piece, block, share):
    """Inset the connected face set `block`: a ring of new vertices `share` of the way from each boundary vertex to
    the block's mean, the block's faces moved onto it and one quad band between the old boundary and the ring. A single
    face gives a ring of 4 and 4 band quads. Returns ([ring vertex ids in boundary order], [new face ids])."""
    block = list(block)
    ed = edges_of([faces[i] if i in block else None for i in range(len(faces))])
    edge_next = {}
    for e, fs in ed.items():
        if len(fs) == 1:
            f = faces[fs[0]]
            for a, b in zip(f, f[1:] + f[:1]):
                if frozenset((a, b)) == e:
                    edge_next[a] = b                    # the boundary walked with the block on its left
    centre = np.mean([co[v] for i in block for v in faces[i]], axis=0)
    ring = {}
    for v in edge_next:
        co.append(co[v] + share * (centre - co[v]))
        ring[v] = len(co) - 1
    kids = []
    for i in block:
        faces[i] = tuple(ring.get(v, v) for v in faces[i])
    for a, b in edge_next.items():
        faces.append((a, b, ring[b], ring[a]))
        piece.append(piece[block[0]])
        kids.append(len(faces) - 1)
    order, v = [], next(iter(edge_next))
    for _ in edge_next:
        order.append(ring[v])
        v = edge_next[v]
    return order, kids


def grid(nx, nz):
    """A flat (nx x nz)-quad grid in x-z, y = 0, x from -nx/2 to nx/2: (co list, faces list, piece list)."""
    at = lambda i, j: j * (nx + 1) + i
    co = [np.array((i - nx / 2, 0.0, j)) for j in range(nz + 1) for i in range(nx + 1)]
    faces = [(at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)) for j in range(nz) for i in range(nx)]
    return co, faces, [1] * len(faces)


def watertight_report(faces):
    """(edges used 3+ times, edges used once) of the live faces: a cut must add no 3+ and no new boundary."""
    uses = [len(f) for f in edges_of(faces).values()]
    return sum(u > 2 for u in uses), sum(u == 1 for u in uses)


# ---------------------------------------------------------------- photo and target side (Blender)
# The nose pad read off each breed's head-front photo (photo px, 4x zoom by eye, 2026-12-15): offsets from the nose
# landmark (right half, top to bottom: the pad's outline where it meets the muzzle's coat), the nostril's centre and half
# size. The French Bulldog's pad is grey on a grey muzzle: its outline is the ridged dome, not the nose roll above it.
PAD = {   # python reference/measure_pad.py: thresholded on the head-front photo (D-MUZZLE-2), px offsets from the nose landmark
    "labrador": {"outline": [(0, -20), (96, -10), (98, 0), (97, 11), (96, 21), (94, 32), (93, 42), (89, 52), (79, 63), (69, 73), (0, 84)],
                 "nostril": (44, 27, 25, 22),
                 # the target's flews edge (overhang_edge) is the muzzle's underside, 27 mm under the mouth line the photo shows
                 # (the lower jaw is tucked 56 mm back): the lip line is the photo's, 177 px under the nose landmark
                 "mouth": 177},
    # D-HEAD-BREEDS: measure_pad.py's threshold reads (beagle, border-collie: a dark nose on a pale muzzle, as the Labrador's)
    "beagle": {"outline": [(0, -26), (65, -17), (79, -8), (86, 1), (88, 10), (87, 20), (83, 29), (77, 38), (70, 47), (66, 56), (0, 66)],
               "nostril": (40, 18, 19, 20)},
    "border-collie": {"outline": [(0, -14), (29, -10), (33, -5), (34, -1), (34, 4), (33, 8), (32, 13), (29, 17), (27, 22), (25, 26), (0, 31)],
                      "nostril": (13, 9, 12, 11)},
    # boxer: a black pad on a black muzzle, no threshold finds it (as the French Bulldog's grey one): outline and nostril read
    # by eye on a 20 px crop of head-front (pad 460..572 across, 198..245 down; nostrils 28 x 22 px at x +-18, 8 under the landmark)
    "boxer": {"outline": [(0, -17), (30, -14), (45, -8), (53, 0), (55, 8), (53, 16), (48, 24), (40, 30), (30, 34), (0, 38)],
              "nostril": (18, 8, 14, 11)},
    "french-bulldog": {"outline": [(0, -3), (41, 1), (42, 5), (42, 10), (41, 14), (41, 19), (40, 23), (38, 28), (34, 33), (30, 37), (0, 42)],
                       "nostril": (19, 17, 12, 15)},
}

import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))  # noqa: E402
from breed_head_data import PAD as _MORE_PAD  # noqa: E402  (D-ALLDOGS-1: the breeds after the Collie)
PAD.update(_MORE_PAD)


def px_hit(skin, cam, k, px):
    """The target's skin point seen at photo pixel `px` through the solved orthographic camera (R rows right / up / back,
    s mask px per mm, t): the ray runs from far in front along the view direction, as retopo_face.eye_frame's."""
    R, s, t = cam
    q = np.asarray(px, float) * k
    origin = R[0] * (q[0] - t[0]) / s - R[1] * (q[1] - t[1]) / s + R[2] * 3000.0
    from mathutils import Vector
    h = skin.ray_cast(Vector(origin), Vector(-R[2]), 6000.0)
    return None if h[0] is None else np.array(h[0])


def nose_features(skin, seen, views, breed_id):
    """The pad on the target in the front plane (x, z, mm): {"outline": closed polygon, mirrored exactly, "nostril": (x, z,
    half x, half z) of the right one, "x": pad half width, "top", "bottom", "nose": the landmark's skin point}."""
    spec, cam, k = PAD[breed_id], seen["head-front"]["cam"], views["head-front"]["k"]
    lm = views["head-front"]["marks"]["nose"] / k
    hit = lambda d: px_hit(skin, cam, k, lm + np.asarray(d, float))
    right = [hit(d) for d in spec["outline"]]
    if any(h is None for h in right):
        raise SystemExit("nose_features: a pad outline pixel misses the target")
    right = np.array([(0.0 if d[0] == 0 else abs(h[0]), h[2]) for h, d in zip(right, spec["outline"])])
    outline = np.vstack([right, right[-2:0:-1] * (-1, 1)])
    nx, nz, hx, hz = spec["nostril"]
    c, a, b = (hit((nx, nz)), hit((nx + hx, nz)), hit((nx, nz - hz)))
    return {"outline": outline, "nostril": (float(abs(c[0])), float(c[2]), float(abs(a[0] - c[0])), float(abs(b[2] - c[2]))),
            "mouth_z": (float(hit((0, spec["mouth"]))[2]) if "mouth" in spec else None),
            "x": float(right[:, 0].max()), "top": float(right[:, 1].max()), "bottom": float(right[:, 1].min()), "nose": hit((0, 0))}


def head_window(cg, ylim, skip):
    """Faces the loops may touch: head quads (piece 1) whose centre lies in front of `ylim` and that share no vertex with
    `skip` (the eyes' and lids' vertices, so the rig's groups are never cut)."""
    return {i for i, f in enumerate(cg.faces) if f is not None and cg.piece[i] == 1 and not skip.intersection(f)
            and np.mean([cg.co[v][1] for v in f]) < ylim}


def cut_curve(cg, curves, project, allowed, closed=False):
    """One loop (a mirrored pair of curves, or one that is its own mirror): mark the edges the curves cross, close the
    parity, cut. Returns the new vertices, new faces and the number of edges the closure added."""
    marked = {}
    for c in curves:
        marked.update(mark_curve(cg.co, cg.faces, c, project, allowed, closed))
    if not marked:
        return [], [], 0
    marked = mirror_marks(cg.co, marked)
    extra = close_parity(cg.co, cg.faces, marked, allowed)
    marked.update({e: 0.5 for e in extra})
    _, made, kids = refine(cg.co, cg.faces, cg.piece, marked)
    allowed.update(kids)
    return made, kids, len(extra)


SLIVER_SHARE = 1.25   # fit_new: a vertex on an edge thinner than this share of LIP_SPACE is not moved
LIP_SPACE = 4.0                 # mm between the lip line and the loops above and below it
LIP_SMOOTH = 2                  # 1-2-1 passes over the lip edge's heights along the loop


def lip_curves(rf, cg, tg, head_ids, eye_y, mouth_z=None, ceil=None):
    """(project, [three polylines in (u, z): above, on, below the flews' lower edge], info). u is the arc length along the
    front edge loop that reaches the mouth corners (rf.mouth_loop, run on a copy so nothing is cut), 0 on the midline; the
    heights are the target's flews' edge read straight in along each loop vertex's outward direction (rf.lip_profile),
    evened 1-2-1 and mirrored, as rf.lay_lip_line reads them."""
    import copy
    try:
        loop, _lower, info = rf.mouth_loop(copy.deepcopy(cg), head_ids, tg["skin"], eye_y)
    except SystemExit:               # only the row's run round the muzzle is needed here, not a band under it to delete
        loop, _lower, info = rf.mouth_loop(copy.deepcopy(cg), head_ids, tg["skin"], eye_y, need_band=False)   # (Bernese, Corgi, Dachshund)
    pts = np.array(cg.co)
    xy = pts[loop][:, :2]
    s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))])
    mid = int(np.argmin(np.abs(xy[:, 0])))
    s -= s[mid]
    outs = [np.array((p[0], p[1] - (pts[loop][:, 1].max() + 20.0), 0.0)) for p in pts[loop]]
    outs = [o / np.linalg.norm(o) for o in outs]
    z = np.full(len(loop), np.nan)
    for i, (p, o) in enumerate(zip(pts[loop], outs)):
        edge, _ = rf.lip_profile(tg["skin"], p, o, info["lipZ"] + np.arange(rf.LIP_WINDOW[0], rf.LIP_WINDOW[1], rf.LIP_WINDOW[2]))
        if edge:
            z[i] = edge[1]
    z = np.where(np.isnan(z), np.nanmean(z) if np.isfinite(z).any() else info["lipZ"], z)
    for _ in range(LIP_SMOOTH):
        z = np.concatenate([[z[0]], 0.25 * z[:-2] + 0.5 * z[1:-1] + 0.25 * z[2:], [z[-1]]])
    z = 0.5 * (z + z[::-1])                                # the loop runs corner to corner: reversed = mirrored
    if mouth_z is not None:                                # the photo's mouth line on the midline, the target's shape along it
        z = z + mouth_z - z[mid]
    if ceil is not None and z.max() + LIP_SPACE - ceil > LIP_SPACE / 2:   # the top curve stays under `ceil` (the pad's bottom); a pointed muzzle
        z = z - (z.max() + LIP_SPACE - ceil)                              # is ~40 mm tall there and a curve across the pad leaves an odd face;
                                                                          # under 2 mm over is left alone (the Beagle's 0.4 mm)
    s = 0.5 * (s - s[::-1])

    def project(p):
        d = np.linalg.norm(xy - p[:2], axis=1)
        k = int(np.clip(np.argmin(d), 0, len(xy) - 2))
        if k > 0 and d[k - 1] < d[k + 1]:
            k -= 1
        a, b = xy[k], xy[k + 1]
        t = np.clip((p[:2] - a) @ (b - a) / ((b - a) @ (b - a)), 0.0, 1.0)
        return (s[k] + t * (s[k + 1] - s[k]), p[2])

    curves = [[(s[i], z[i] + off) for i in range(len(s))] for off in (LIP_SPACE, 0.0, -LIP_SPACE)]
    return project, curves, {**info, "lipEdgeZ": np.round(z, 1).tolist(), "loopU": np.round(s, 1).tolist()}


NOSTRIL_INSET = 0.4             # share of the way to its centre a nostril cell's ring is drawn
INNER_SHARE = 0.75              # the inner loop's size over the pad outline's
RING0_CAP = 0.9                 # ring 1 stays inside this share of ring 0's reach: a pad wider than the block folded every ring over the cage (Pug 830 head crossings, Shih Tzu 150)


def star_of(cg, allowed, zc):
    """(centre vertex, ring of 8 boundary vertices in the faces' winding, the 4 faces) of the 4 quads round the valence-4
    midline vertex nearest height zc: the block the pad is rebuilt in. Its boundary is the only thing kept, so no loop
    leaves it."""
    fs = {}
    for i in allowed:
        f = cg.faces[i]
        if f is not None:
            for v in f:
                fs.setdefault(v, []).append(i)
    cand = [v for v, l in fs.items() if len(l) == 4 and abs(cg.co[v][0]) < EPS]
    if not cand:
        raise SystemExit("star_of: no valence-4 midline vertex in the nose window")
    c = min(cand, key=lambda v: abs(cg.co[v][2] - zc))
    faces, ring = list(fs[c]), []
    nxt = {}
    for i in faces:
        f = cg.faces[i]
        k = f.index(c)
        a, b, d = f[(k + 1) % 4], f[(k + 2) % 4], f[(k + 3) % 4]
        nxt[a] = (b, d)
    v = next(iter(nxt))
    for _ in range(4):
        b, d = nxt[v]
        ring += [v, b]
        v = d
    return c, ring, faces


def skin_at(skin, x, z):
    """The target's skin point seen straight along y at (x, z), first hit from the front."""
    from mathutils import Vector
    h = skin.ray_cast(Vector((x, -3000.0, z)), Vector((0, 1, 0)), 6000.0)
    return None if h[0] is None else np.array(h[0])


def outline_radius(poly, centre, angle):
    """Distance from `centre` along `angle` (radians, in x-z) to the closed polygon `poly` (x-z): the outermost crossing."""
    d = np.array((np.cos(angle), np.sin(angle)))
    best = 0.0
    for p, q in zip(poly, np.roll(poly, -1, 0)):
        h = seg_cross(centre, centre + 1e4 * d, p, q)
        if h:
            best = max(best, h[0] * 1e4)
    return best


def build_nose(cg, skin, allowed, feat):
    """Rebuild the 4 quads round the midline vertex nearest the pad's middle as: ring 0 (their boundary, kept), ring 1 on
    the pad's outline, ring 2 (INNER_SHARE of it), a centre vertex and 4 centre cells; the left and right cells (the
    nostrils) are inset once more. The philtrum is the midline chain through all of it. All on the target's skin.
    Returns the new vertices."""
    zc = 0.5 * (feat["top"] + feat["bottom"])
    c, r0, old = star_of(cg, allowed, zc)
    n0 = len(cg.co)
    for i in old:
        cg.faces[i] = None
    centre = np.array((0.0, zc))
    ang = [np.arctan2(cg.co[v][2] - zc, cg.co[v][0]) for v in r0]
    r1, r2 = [], []
    for v, a in zip(r0, ang):
        # trap: the pad outline can be wider than the 4-quad block (flat or small-nosed breeds); ring 1 on it would sit OUTSIDE ring 0
        # and fold over the cage's own faces, so the outline is capped by ring 0's own distance from the pad's middle.
        cap = RING0_CAP * float(np.hypot(cg.co[v][0], cg.co[v][2] - zc))
        outer = min(outline_radius(feat["outline"], centre, a), cap)
        for ring, share in ((r1, 1.0), (r2, INNER_SHARE)):
            rad = share * outer
            x, z = (0.0 if abs(cg.co[v][0]) < EPS else rad * np.cos(a)), zc + rad * np.sin(a)
            p = skin_at(skin, x, z)
            if p is None:
                raise SystemExit("build_nose: a ring point misses the skin")
            p[0] = x
            cg.co.append(p)
            ring.append(len(cg.co) - 1)
    p = skin_at(skin, 0.0, zc)
    p[0] = 0.0
    cg.co[c] = p
    n = len(r0)
    for k in range(n):                             # ring 0 is mirrored only to ~0.05 mm: exact mirror of the rings by slot
        m = min(range(n), key=lambda j: np.linalg.norm(cg.co[r0[j]] * (-1, 1, 1) - cg.co[r0[k]]))
        if cg.co[r0[k]][0] < -EPS:
            for ring in (r1, r2):
                cg.co[ring[k]] = cg.co[ring[m]] * (-1, 1, 1)
    new = []

    def quad(*q):
        cg.faces.append(tuple(int(x) for x in q))
        cg.piece.append(1)
        allowed.add(len(cg.faces) - 1)
        new.append(len(cg.faces) - 1)

    for k in range(n):
        j = (k + 1) % n
        quad(r0[k], r0[j], r1[j], r1[k])
        quad(r1[j], r1[k], r2[k], r2[j])
    for k in range(0, n, 2):
        quad(c, r2[(k + 1) % n], r2[k], r2[(k - 1) % n])
    return list(range(n0, len(cg.co)))


PAD_MIDLINE = 0.5               # the landmark's skin point may stand this share of the pad's half width off x = 0 (kept: <= 0.19)
PAD_FACING = 1.0                # a pad block deeper (y) than this share of its height (z) faces up, not to the camera


def pad_off_block(cg, allowed, feat):
    """None when the photo's pad can go on its block (star_of round the pad's middle), else why not. The pad is drawn in the
    front plane and its rings are cast straight along y, so the block must face the front and hold the pad's middle seen from
    there. Trap (D-PAD-BLOCK): a pad read off a misregistered head-front photo (German Shepherd 95 mm under the block, Corgi and
    Great Dane above or below it) or a block on the muzzle's top (Bernese, Great Dane: 1.3-2.8 deeper than tall) put ring 1
    outside ring 0 or 50 mm behind it, and the band folded (200-900 head crossings). Kept: Golden 0.67, Beagle 0.93, Boxer 0.96."""
    if abs(feat["nose"][0]) > PAD_MIDLINE * feat["x"]:   # the nose landmark is on the midline: off it, the camera is off
        return "landmark off the midline"                  # (Cocker Spaniel: 27 mm, pad half width 25; 615 head crossings)
    zc = 0.5 * (feat["top"] + feat["bottom"])
    _c, r0, _ = star_of(cg, allowed, zc)
    ring = np.array([cg.co[v] for v in r0])
    if not inside(ring[:, [0, 2]], (0.0, zc)):
        return "middle off the block"
    if np.ptp(ring[:, 1]) > PAD_FACING * np.ptp(ring[:, 2]):
        return "block faces up"
    return None


def inside(poly, p):
    """Point-in-polygon (even-odd) for 2D `poly`."""
    x, z = p
    hit = False
    for (x1, z1), (x2, z2) in zip(poly, np.roll(poly, -1, 0)):
        if (z1 > z) != (z2 > z) and x < x1 + (z - z1) * (x2 - x1) / (z2 - z1):
            hit = not hit
    return hit


def refine_pad(cg, allowed, feat):
    """Every edge of the pad's faces cut once (2 x 2 per face; the parity closure carries it through the ring between the
    block's boundary and the pad outline). Pad faces = those whose centre lies in the outline, seen from the front."""
    def pad_faces():
        ed, out = edges_of(cg.faces), set()
        for i in allowed:
            f = cg.faces[i]
            if f is not None and inside(feat["outline"], np.mean([(cg.co[v][0], cg.co[v][2]) for v in f], axis=0)):
                out.add(i)
        # A pad cell with a neighbour outside the window (an upturned boxer nose runs up to the lids' own faces) stays whole:
        # the parity closure only walks allowed faces, so a cut edge into a walled-off face left it with one mark.
        return {i for i in out if all(g in allowed for e in zip(cg.faces[i], cg.faces[i][1:] + cg.faces[i][:1])
                                      for g in ed[frozenset(e)])}
    marked = {}
    for i in pad_faces():
        f = cg.faces[i]
        for a, b in zip(f, f[1:] + f[:1]):
            marked[frozenset((a, b))] = 0.5
    if marked:
        marked.update({e: 0.5 for e in close_parity(cg.co, cg.faces, marked, allowed)})
        _, _, kids = refine(cg.co, cg.faces, cg.piece, marked)
        allowed.update(kids)
    return pad_faces()


NOSTRIL_TAIL = 0.9               # how far past its ring a comma's tail vertex is pulled, in ring radii
NOSTRIL_DENT = 0.25              # the nostril's dent, share of its half width


def nostril_commas(cg, allowed, pad, feat):
    """The two nostrils: the pad cell nearest each nostril's centre inset (a ring of 4 round a smaller cell), the ring's
    outer-lower vertex drawn out into a comma's tail. Returns [(ring vertices, cell face)] for the right and left."""
    nx, nz, hx, hz = feat["nostril"]
    made = []
    for sign in (1, -1):
        cells = [i for i in pad if cg.faces[i] is not None]
        cell = min(cells, key=lambda i: np.linalg.norm(np.mean([(cg.co[v][0] * sign, cg.co[v][2]) for v in cg.faces[i]], axis=0) - (nx, nz)))
        mid = np.mean([cg.co[v] for v in cg.faces[cell]], axis=0)
        ring, kids = inset(cg.co, cg.faces, cg.piece, [cell], NOSTRIL_INSET)
        allowed.update(kids)
        if made:    # the second tail is the first one's mirror: two corners of a tilted cell can score alike and pick unmirrored
            tail = min(ring, key=lambda v: np.linalg.norm(cg.co[v] - made[0][2] * (-1, 1, 1)))
        else:
            tail = max(ring, key=lambda v: sign * (cg.co[v][0] - mid[0]) - 0.5 * (cg.co[v][2] - mid[2]))
        was = cg.co[tail].copy()
        cg.co[tail] = cg.co[tail] + NOSTRIL_TAIL * (cg.co[tail] - mid) * np.array((1.0, 0.0, 1.0))
        made.append((ring, cell, was))
    return made


def dent_nostrils(cg, tg, made, feat):
    """Each nostril's ring and cell pushed NOSTRIL_DENT of its half width into the target's skin, along its normal. The first
    nostril is dented and the second is its mirror vertex for vertex: the target is not symmetric, and on a boxer's upturned
    nose the left nostril's nearest skin was 6 mm across the pad, which left that ring with no mirror (symmetrize_new)."""
    from mathutils import Vector
    depth = NOSTRIL_DENT * feat["nostril"][2]
    keep, first = [], {}
    for ring, cell, _was in made:
        mine = set(ring) | set(cg.faces[cell])
        if first:
            for v in mine:
                u = min(first, key=lambda w: np.linalg.norm(first[w][0] * (-1, 1, 1) - cg.co[v]))
                cg.co[v] = first[u][1] * (-1, 1, 1)
        else:
            for v in mine:
                p, n, _i, _d = tg["skin"].find_nearest(Vector(cg.co[v]))
                first[v] = (cg.co[v].copy(), np.array(p) - depth * np.array(n))
                cg.co[v] = first[v][1]
        keep.extend(mine)
    return keep


FIT_ROUNDS = 20
FIT_CAP = 3.0                   # mm a vertex may move per fit round (retopo_head.MISS_CAP)


def fit_new(rf, cg, tg, new, src, hold=()):
    """Move the new vertices and their neighbours until the SUBDIVIDED surface lies on the target's skin (the part of
    retopo_head.fit_limit the new loops need: it moves every head vertex, this one only the muzzle's, so the eyes and the
    rest of the R1 fit stay as they are). Works on a throwaway object built from `cg`, vertex order kept; returns the moved
    ids. `hold`: vertices the fit leaves alone. Why: the cage's control points stand outside the target, so denser loops over the same points would stand proud
    of it by more than the Multires detail's 6 mm reach."""
    from mathutils import Vector
    rh, rv = rf.rh, rf.rv
    keep = [i for i, q in enumerate(cg.faces) if q is not None]
    faces = np.array([cg.faces[i] for i in keep])
    fpiece = np.array([rf.PIECE.get(cg.piece[i], cg.piece[i]) if isinstance(cg.piece[i], str) else cg.piece[i] for i in keep])
    co = np.array(cg.co)
    nb = rv.neighbours(faces, len(co))
    # Not an old vertex of a sliver (an edge under SLIVER_SHARE of the loop spacing): the fit pulls its neighbours toward the skin
    # by different amounts and folds a cell thinner than the pull (the beagle's muzzle side wall, 1-5 mm cells: 190 crossings).
    # Held where it is, the loop through it stays on its cage edge and the surface keeps its R1 shape.
    thin = {v for q in faces for a, b in zip(q, np.roll(q, -1)) if np.linalg.norm(co[a] - co[b]) < SLIVER_SHARE * LIP_SPACE for v in (a, b) if v not in new}
    free = sorted((set(new) | {w for v in new for w in nb[v]}) - thin - set(hold))
    if not free:                     # no loop went in (Pomeranian): nothing to fit
        return []
    mirror = rh.mirror_by_tree(co, 0.05)
    obj = rh.make_object("k9_muzzle_fit", co, faces, fpiece, src)
    for _ in range(FIT_ROUNDS):
        sub = rh.evaluated(obj)[0][:len(co)]
        miss = np.zeros_like(co)
        for v in free:
            miss[v] = np.array(tg["skin"].find_nearest(Vector(sub[v]))[0]) - sub[v]
        for _s in range(2):
            miss[free] = 0.5 * miss[free] + 0.5 * np.array([miss[list(nb[v] & set(free))].mean(0) if nb[v] & set(free) else miss[v] for v in free])
        size = np.linalg.norm(miss, axis=1)[:, None]
        miss *= np.minimum(1.0, FIT_CAP / np.maximum(size, 1e-9))
        co = rv.symmetrize(co + 0.9 * miss, mirror)
        obj.data.vertices.foreach_set("co", co.ravel())
        obj.data.update()
    me = obj.data
    bpy_data = __import__("bpy").data
    bpy_data.objects.remove(obj)
    bpy_data.meshes.remove(me)
    for v in free:
        cg.co[v] = co[v]
    return free


UNFOLD_ROUNDS = 8


def fold_cage(rh, obj, co, kd):
    """Cage vertices nearest a head crossing (rh.crossing_vertices on the subdivided skin) with the cage at `co`."""
    obj.data.vertices.foreach_set("co", co.ravel())
    obj.data.update()
    full, tris, piece, _ = rh.evaluated(obj)
    return {kd.find(full[b])[1] for b in rh.crossing_vertices(full, tris, piece, (1,))}


def unfold_fit(rf, cg, pre, fitted, src):
    """Put the fitted vertices round every head crossing the fit left in the finished loops back where they were before
    it (`pre`, the cage's coordinates then), with their mirrors, round after round until no crossing is the fit's.
    Returns the vertices put back. Why (D-FIT-FOLD): the fit pulls a sparse R1 cell's corners toward a skin that turns
    under them (Boxer's upturned pad, the Schnauzer's and Golden's lip corners, the Great Dane's flews) and one cell folds
    over its neighbour: 200-5900 head crossings the unfitted loops do not have. Run on the finished loops (after the dents
    and symmetrize_new), so a fit that folds nothing there is untouched (Beagle, Pug, Shih Tzu: same output)."""
    from mathutils import kdtree
    rh = rf.rh
    obj, faces = probe_object(rf, cg, src, "k9_muzzle_unfold")
    co = np.array(cg.co)
    nb = rf.rv.neighbours(faces, len(co))
    mirror = rh.mirror_by_tree(co, 0.05)
    kd = kdtree.KDTree(len(co))
    for i, p in enumerate(rh.evaluated(obj)[0][:len(co)]):     # the subdivided ids start with the cage's (fit_new's `sub`)
        kd.insert(p, i)
    kd.balance()
    fit, back = set(fitted), set()
    unfit = co.copy()
    unfit[fitted] = pre[fitted]
    before = fold_cage(rh, obj, unfit, kd)
    for _ in range(UNFOLD_ROUNDS):
        made = fold_cage(rh, obj, co, kd) - before
        ring = (made | {w for v in made for w in nb[v]}) & fit - back
        if not ring:
            break
        ring |= {int(mirror[v]) for v in ring} & fit
        idx = sorted(ring)
        co[idx] = pre[idx]
        back |= ring
    me = obj.data
    __import__("bpy").data.objects.remove(obj)
    __import__("bpy").data.meshes.remove(me)
    for v in back:
        cg.co[v] = co[v]
    return back


def symmetrize_new(cg, new, tol=2.0):
    """Exact X mirror of the new vertices: each pairs with the new vertex nearest its reflection (within `tol` mm) and both
    take the mean; a midline vertex goes to x = 0. The target is not symmetric, so every fit and dent leaves 0.1-0.5 mm of
    it, and retopo_face's mirror_by_tree accepts only 0.05."""
    P = np.array([cg.co[v] for v in new])
    done = set()
    for k, v in enumerate(new):
        if v in done:
            continue
        d = np.linalg.norm(P - cg.co[v] * (-1, 1, 1), axis=1)
        j = int(d.argmin())
        if d[j] > tol:
            raise ValueError(f"symmetrize_new: vertex {v} has no mirror within {tol} mm")
        u = new[j]
        m = 0.5 * (cg.co[v] + cg.co[u] * (-1, 1, 1))
        if u == v:
            m[0] = 0.0
            cg.co[v] = m
        else:
            cg.co[v], cg.co[u] = m, m * (-1, 1, 1)
        done |= {v, u}


def probe_object(rf, cg, src, name):
    """(throwaway object of `cg` as the gates build it, its faces). Trap: wound as the gates wind it (rf.oriented); a face
    wound against its neighbour makes their edge non-manifold to the subdivision, which then creases it, and the probe
    counted 15 crossings on a Shih Tzu head the gate passes."""
    keep = [i for i, q in enumerate(cg.faces) if q is not None]
    fpiece = np.array([rf.PIECE.get(cg.piece[i], cg.piece[i]) if isinstance(cg.piece[i], str) else cg.piece[i] for i in keep])
    co = np.array(cg.co)
    faces = rf.oriented([cg.faces[i] for i in keep], fpiece, co, "k9_socket_slot" in src.data.attributes)
    return rf.rh.make_object(name, co, faces, fpiece, src), faces


def head_crossings(rf, cg, src):
    """Head crossings (piece 1) of `cg`'s subdivided skin, on a throwaway object."""
    rh = rf.rh
    obj, _ = probe_object(rf, cg, src, "k9_muzzle_probe")
    full, tris, piece, _ = rh.evaluated(obj)
    me = obj.data
    __import__("bpy").data.objects.remove(obj)
    __import__("bpy").data.meshes.remove(me)
    return len(rh.crossing_vertices(full, tris, piece, (1,)))


def pad_folds(rf, cg, tg, allowed, f, src):
    """True when the pad (build_nose, refine_pad, nostril_commas, tried on a copy) adds head crossings. Why (D-PAD-BLOCK):
    a block that holds the pad and faces the front can still sit proud of or behind the skin the rings are cast onto
    (Shiba Inu: ring 1 7 mm in front of ring 0, 11 crossings); the lip loops go in without it."""
    import copy
    trial, room = copy.deepcopy(cg), set(allowed)
    build_nose(trial, tg["skin"], room, f)
    nostril_commas(trial, room, refine_pad(trial, room, f), f)
    return head_crossings(rf, trial, src) > head_crossings(rf, cg, src)


def add_muzzle_loops(rf, cg, tg, seen, views, breed_id, eye_y, skip, src):
    """Cut the nose and mouth loops into `cg` (retopo_face's Cage, after the eyes, or on the R1 cage with no eye cut for
    the cut-ready stage, D-CUT-FIRST). Returns {"new": [vertex ids], ...}. A breed with no solved head-front camera
    (Dachshund) gets the lip loops only: the pad is read off that photo and nothing else places it."""
    try:
        f = nose_features(tg["skin"], seen, views, breed_id) if "head-front" in seen else None
    except SystemExit:               # a pad pixel misses the target (Yorkshire Terrier): the lip loops still go in
        f = None
    pts = np.array(cg.co)
    head_ids = np.unique([v for i, q in enumerate(cg.faces) if q is not None and cg.piece[i] == 1 for v in q])
    nose_y = pts[head_ids][:, 1].min()
    ylim = nose_y + 0.75 * (eye_y - nose_y)
    allowed = head_window(cg, ylim, set(skip))
    n0 = len(cg.co)
    report = {"pad": {k: np.round(f[k], 1).tolist() for k in ("x", "top", "bottom", "nostril")} if f else None, "passes": []}
    off = pad_off_block(cg, allowed, f) if f else None
    if f and not off and pad_folds(rf, cg, tg, allowed, f, src):
        off = "pad folds the skin"
    if off:                          # the photo's pad does not fit the cage (D-PAD-BLOCK): its mouth line is not trusted either
        report["padOff"], f = off, None
    proj, curves, lip = lip_curves(rf, cg, tg, head_ids.tolist(), eye_y, f["mouth_z"] if f else None,
                                   f["bottom"] - 2 * LIP_SPACE if f else None)     # read before the nose rebuilds the rows it walks
    commas = []
    if f:
        build_nose(cg, tg["skin"], allowed, f)
        pad = refine_pad(cg, allowed, f)
        commas = nostril_commas(cg, allowed, pad, f)
    report["lip"] = lip
    win = allowed                    # the lip curves' window: widened to the eye's depth if a short muzzle walls a curve's end off
    for c in curves:
        try:
            made, kids, extra = cut_curve(cg, [c], proj, win)
        except ValueError:           # the curve ends in a face the window walls off from the others (cut_curve cuts nothing before it raises)
            made = None
        if made is None:
            win = allowed | head_window(cg, nose_y + 0.93 * (eye_y - nose_y), set(skip))
            made, kids, extra = cut_curve(cg, [c], proj, win)
        elif not made and not report["passes"]:
            # the FIRST curve cuts nothing: the window lies wholly in front of the lip row (Pomeranian: a one-cell muzzle,
            # 12 faces in front of y -104, the mouth row's faces centred at y -98.6, the eye at -97.2; D-LIP-WIDEN). The
            # window goes to the eye's depth (its vertices stay skipped). A later empty pass is left alone (Pug, Shih Tzu:
            # one lip loop and two empty passes are their passing result)
            win = allowed | head_window(cg, eye_y, set(skip))
            made, kids, extra = cut_curve(cg, [c], proj, win)
        allowed.update(kids)
        report["passes"].append(("lip", len(made), extra))
    new = list(range(n0, len(cg.co)))
    # The nostril rings are held: dent_nostrils places them on the skin itself, and the fit drew a boxer's ring vertex 12 mm
    # across the pad onto the midline (its mirror then had no partner: symmetrize_new).
    pre = np.array(cg.co)
    fitted = fit_new(rf, cg, tg, new, src, hold={v for ring, cell, _ in commas for v in set(ring) | set(cg.faces[cell])})
    keep = dent_nostrils(cg, tg, commas, f) if f else []
    symmetrize_new(cg, new)
    back = unfold_fit(rf, cg, pre, fitted, src) if fitted else set()
    if back:
        symmetrize_new(cg, new)
    report["fitted"] = len(fitted) - len(back)
    return {"new": new, "keep": keep, "report": report}


def selftest():
    # a segment test, and a loop cut across a 6 x 4 grid: 6 quads -> 12 along one row, none else, symmetric
    assert seg_cross(np.array((0., 0)), np.array((2., 0)), np.array((1., -1)), np.array((1., 1))) == (0.5, 0.5)
    assert seg_cross(np.array((0., 0)), np.array((2., 0)), np.array((3., -1)), np.array((3., 1))) is None
    co, faces, piece = grid(6, 4)
    ring_open = watertight_report(faces)
    allowed = set(range(len(faces)))
    xz = lambda p: (p[0], p[2])
    m = mark_curve(co, faces, [(-9, 1.5), (9, 1.5)], xz, allowed)
    assert len(m) == 7 and not odd_faces(faces, m)
    _, made, kids = refine(co, faces, piece, m)
    assert len(made) == 7 and len([f for f in faces if f]) == 24 + 6 and watertight_report(faces) == (0, ring_open[1] + 2)
    # a loop that ends inside the grid: 2 odd faces, closed by one extra edge pair; still a valid quad mesh, mirrored
    co, faces, piece = grid(6, 4)
    m = mark_curve(co, faces, [(-1.5, 2.2), (1.5, 2.2)], xz, allowed)
    assert len(m) == 3 and len(odd_faces(faces, m)) == 2, (len(m), odd_faces(faces, m))
    m.update({e: 0.5 for e in close_parity(co, faces, m, allowed)})
    assert not odd_faces(faces, m)
    n0 = len([f for f in faces if f])
    refine(co, faces, piece, m)
    assert watertight_report(faces) == ring_open and all(len(f) == 4 for f in faces if f)
    by = {tuple(np.round(p, 6)) for p in co}
    assert all(tuple(np.round(p * (-1, 1, 1), 6)) in by for p in co), "mirror"
    assert len([f for f in faces if f]) > n0
    # a closed square ring (the pad outline) cut in a grid, ends meeting: no parity left to close
    co, faces, piece = grid(8, 8)
    allowed, ring_open = set(range(len(faces))), watertight_report(faces)
    sq = [(-1.9, 2.1), (1.9, 2.1), (1.9, 5.9), (-1.9, 5.9)]
    m = mark_curve(co, faces, sq, xz, allowed, closed=True)
    assert not odd_faces(faces, m), odd_faces(faces, m)
    refine(co, faces, piece, m)
    assert watertight_report(faces) == ring_open
    # a face inset: 1 face -> 5, ring of 4
    co, faces, piece = grid(2, 2)
    ring_open = watertight_report(faces)
    ring, kids = inset(co, faces, piece, [0], 0.4)
    assert len(ring) == 4 and len(kids) == 4 and len([f for f in faces if f]) == 8 and watertight_report(faces) == ring_open
    print("muzzle_loops selftest ok")


if __name__ == "__main__":
    selftest()
