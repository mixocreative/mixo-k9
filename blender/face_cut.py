"""FACE CUT - plan step R2 (D-FACE-R2): the pure rules for opening the eyes and the mouth in a retopologised head
(retopo_head.py's R1 cage). numpy only; retopo_face.py does the Blender side. `python face_cut.py` runs the selftest.

Job: how big the photo's eye is (opening_mm; where it is comes from photo_fit.triangulate); which cage vertices the cut walks (ring_inside,
edge_loop, band_below); where the lip line lies on the target (overhang_edge) and how the rows round a moved
row follow it (follow_z); the shapes grown into the head (cavity_rings, tongue_rings).
Traps:
  - The eye is placed and sized from the PHOTO, not the target: Hunyuan's eyes are half shut, the photo's are
    round and open. Its place is the eye landmark triangulated through the photo sheet's cameras; a front view's
    ratios alone (the eye's height over the nose) lie: the camera looks down the muzzle.
  - The mouth is the band of quads under an edge loop, deleted (band_below, the v2 base's way): the lower lip is
    the band's bottom row, drawn up under the upper one; the corners are edges, so everything stays mirrored.
  - Rings must keep one slot order from the rim inward, or the quads between them twist: every ring here is
    built in the rim's own order (the rim is ordered once, by retopo_v2.pair_rim, against the first lens ring).
"""
import numpy as np

# The eye's opening in the photo, photo pixels (across, up), measured by eye on the head-front photo at 4x
# (2026-12-15): the lid aperture, not the iris. Per breed: the landmarks hold no eye size.
EYE_OPEN_PX = {"french-bulldog": (61.0, 46.0), "labrador": (76.0, 54.0),
               # D-HEAD-BREEDS: read by eye on 20 px grid crops of each head-front photo (the collie's and the boxer's are whole-dog photos)
               "beagle": (84.0, 56.0), "border-collie": (34.0, 28.0), "boxer": (34.0, 30.0)}

import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))  # noqa: E402
from breed_head_data import EYE_OPEN_PX as _MORE_OPEN  # noqa: E402  (D-ALLDOGS-1: the breeds after the Collie)
EYE_OPEN_PX.update(_MORE_OPEN)


def opening_mm(open_px, k, scale):
    """(half across, half up) mm of the eye's opening: `open_px` photo px, k mask px per photo px, `scale` the
    view's solved camera's mask px per mm (photo_fit's camera s)."""
    return 0.5 * open_px[0] * k / scale, 0.5 * open_px[1] * k / scale


def eye_angles(radius, half_across, half_up, over=1.0):
    """(along the corners, up) half angles on the eyeball (face_v2.EYE_THETA) for an opening of the given half
    sizes in mm at the lid margin, which lies `over` mm off a ball of `radius` mm."""
    rho = radius + over
    if max(half_across, half_up) >= rho:
        raise ValueError("eye_angles: the opening is wider than the ball")
    return float(np.arcsin(half_across / rho)), float(np.arcsin(half_up / rho))


def ring_inside(quads, rim):
    """For a cyclic `rim` (vertex ids): (the quads it closes in: the smaller side, found by flooding over every
    edge but the rim's, the ring one step OUTSIDE the rim in the rim's order). Each rim vertex must have exactly
    one edge to a vertex neither on the rim nor inside: the inset ring's spoke (retopo_v2.inset made it so).
    Why a flood: a distance test for the patch's inner vertices took a spoke for one."""
    quads = np.asarray(quads)
    rim_edges = {frozenset((int(x), int(y))) for x, y in zip(rim, np.roll(rim, -1))}
    by_edge = {}
    for f, q in enumerate(quads):
        for x, y in zip(q, np.roll(q, -1)):
            by_edge.setdefault(frozenset((int(x), int(y))), []).append(f)
    side = np.full(len(quads), -1)
    for seed in range(len(quads)):
        if side[seed] >= 0:
            continue
        side[seed], todo = seed, [seed]
        while todo:
            f = todo.pop()
            for x, y in zip(quads[f], np.roll(quads[f], -1)):
                e = frozenset((int(x), int(y)))
                if e not in rim_edges:
                    for g in by_edge[e]:
                        if side[g] < 0:
                            side[g] = seed
                            todo.append(g)
    labels, counts = np.unique(side, return_counts=True)
    if len(labels) < 2:
        raise ValueError("ring_inside: the rim closes nothing off")
    patch = np.nonzero(side == labels[np.argmin(counts)])[0]
    rim_set = set(int(x) for x in rim)
    inner = {int(v) for q in quads[patch] for v in q} - rim_set
    nb = {}
    for q in quads:
        for x, y in zip(q, np.roll(q, -1)):
            nb.setdefault(int(x), set()).add(int(y))
            nb.setdefault(int(y), set()).add(int(x))
    outside = []
    for x in rim:
        out = nb[int(x)] - rim_set - inner
        if len(out) != 1:
            raise ValueError(f"ring_inside: rim vertex {x} has {len(out)} spokes out, not 1")
        outside.append(out.pop())
    return patch, np.array(outside)


def edge_loop(quads, a, b, keep_going):
    """Vertex ids of the edge loop through edge a -> b, walked past b while keep_going(vertex) holds: at each
    vertex the next edge is the one sharing no face with the edge just walked (a quad grid's straight line).
    Stops at a vertex that is not of valence 4 (a pole: the line is not defined past it) or where keep_going
    fails (that vertex is the last). Returns [a, b, ...]."""
    faces_of = {}
    for f, q in enumerate(quads):
        for x in q:
            faces_of.setdefault(int(x), set()).add(f)
    nb = {}
    for q in quads:
        for x, y in zip(q, np.roll(q, -1)):
            nb.setdefault(int(x), set()).add(int(y))
            nb.setdefault(int(y), set()).add(int(x))
    out = [int(a), int(b)]
    while keep_going(out[-1]) and len(nb[out[-1]]) == 4:
        p, c = out[-2], out[-1]
        walked = faces_of[p] & faces_of[c]
        nxt = [x for x in nb[c] if x != p and not (faces_of[c] & faces_of[x]) & walked]
        if len(nxt) != 1 or nxt[0] in out:
            break
        out.append(nxt[0])
    return out


def band_below(quads, loop, below):
    """The row of quads under an edge path `loop` (below(quad ids) -> bool picks, of the two quads on each
    loop edge, the one under it) and the row of vertices along its bottom, one per loop vertex in loop order
    (each loop vertex's edge down through the band). Deleting the band opens the mouth: upper lip = loop,
    lower lip = that bottom row; at both ends the hole ends on the band's end edge (a mouth corner that is an
    edge, as in the v2 base: closing a hole on one shared corner vertex left the throat's cap strip skewed,
    one slot off, and so not mirrored)."""
    quads = np.asarray(quads)
    on = set(int(x) for x in loop)
    band, lower = [], []
    for x, y in zip(loop, loop[1:]):
        faces = [f for f, q in enumerate(quads) if {int(x), int(y)} <= set(q.tolist())]
        pick = [f for f in faces if below(quads[f])]
        if len(pick) != 1:
            raise ValueError(f"band_below: edge {x}-{y} has {len(pick)} quads below it, not 1")
        band.append(pick[0])
    for i, x in enumerate(loop):
        down = {int(v) for f in band[max(0, i - 1):i + 1] for v in quads[f] if int(v) not in on}
        q = quads[band[min(i, len(band) - 1)]].tolist()
        k = q.index(int(x))
        nxt = [int(q[(k + 1) % 4]), int(q[(k - 1) % 4])]
        pick = [v for v in nxt if v in down]
        if len(pick) != 1:
            raise ValueError(f"band_below: loop vertex {x} has no single edge down")
        lower.append(pick[0])
    return np.array(band), np.array(lower)


def overhang_edge(zs, depth, min_step=3.0):
    """(index, z) of a hanging lip's lower edge on one vertical depth profile: zs ascending, depth[i] how far a
    ray from outside travelled to the surface at zs[i] (NaN: no hit). The edge is the largest step where, going
    UP, the surface comes OUT (the jaw under the flews, then the flews' front): the upper sample of that step.
    None when no step reaches `min_step` mm (no overhang: a long muzzle's lips meet flush).
    Trap: the window must stop below the nose, whose leather overhangs the philtrum the same way."""
    d = np.asarray(depth, float)
    step = d[:-1] - d[1:]
    step[np.isnan(step)] = -np.inf
    i = int(np.argmax(step))
    return None if step[i] < min_step else (i + 1, float(zs[i + 1]))


def follow_z(z, old, new, span):
    """Height z of a vertex near a row moved from height `old` to `new`: the column between
    floor = min(old, new) - span[0] and top = max(old, new) + span[1] is stretched piecewise linearly so that
    old goes to new; outside it nothing moves. Monotone, so rows keep their order (no fold).
    Trap: a floor of old - span[0] alone lies ABOVE new when the row drops further than span[0] (the French
    Bulldog's mouth corners drop 14 mm): the rows under it would be flipped over it."""
    floor, top = min(old, new) - span[0], max(old, new) + span[1]
    if floor < z <= old:
        return floor + (z - floor) * (new - floor) / (old - floor)
    if old < z < top:
        return new + (z - old) * (top - new) / (top - old)
    return z


def cavity_rings(ring, n_upper, corner_y, lip_z, steps):
    """The mouth's inside, grown from the lips' hole `ring` (points (m, 3): upper lip corner to corner, then
    the lower lip back; the first n_upper are the upper's). Each step (t, up, down, narrow) is one ring: every
    point goes share t of the way to the throat point (its x times THROAT_X, its y pulled toward the corner's
    by THROAT_Y, z from its own lip's height toward lip_z by t), the upper half `up` mm above that (the palate),
    the lower `down` below it (the floor), x narrowed. The face_v2 cavity's rule, in this head's frame (nose toward -y)."""
    ring = np.asarray(ring, float)
    out = []
    for t, up, down, narrow in steps:
        q = np.column_stack([ring[:, 0] * THROAT_X, corner_y + (ring[:, 1] - corner_y) * THROAT_Y, np.full(len(ring), lip_z)])
        r = ring + (q - ring) * t
        r[:, 0] = ring[:, 0] * narrow + (q[:, 0] - ring[:, 0] * narrow) * t
        side = np.where(np.arange(len(ring)) < n_upper, up, down)
        # the first ring (the lips' roll) keeps the lips' own height, half the step off: at the lip line's
        # height a sloping lip folded over it. The deeper rings blend their lip's height into lip_z: at lip_z alone
        # (a curved mouth line, high at the corners, set the front's floor at the corners' height: it came up
        # through the lip), so each point keeps its own lip's height, eased toward lip_z as it goes in
        r[:, 2] = ring[:, 2] + 0.5 * side if t < 0.2 else ring[:, 2] * (1 - t) + lip_z * t + side
        out.append(r)
    return out


THROAT_X, THROAT_Y = 0.45, 0.3


def tongue_rings(stations, slots=8, power=2.6):
    """Rings of `slots` points round each station (y, x middle 0, z, half width, half thickness): a rounded
    box section (|sin|, |cos| to 2/power), root to tip."""
    phi = np.arange(slots) * 2 * np.pi / slots
    shape = lambda v: np.sign(v) * np.abs(v) ** (2 / power)
    return [np.column_stack([w * shape(np.sin(phi)), np.full(slots, y), z + t * shape(np.cos(phi))]) for y, z, w, t in stations]


def set_back(points, outer, centre, gaze, axis, ahead, gap, behind_from=None):
    """`points` moved out of the wedge the lids sweep when they blink, so no fixed skin face spans the opening at a
    corner. The lids turn about the corner line (through centre + gaze * ahead, direction `axis`); each lid's
    outermost ring `outer` (points) sweeps, in front of the line, every place nearer the line than its own
    outline: radius r(|u|) at distance u along the line (interpolated, 0 past the corner). A point in front of the
    line (on the gaze's side) closer than r(|u|) + gap is pushed straight out from the line to that radius.
    Why: R2's first skin row beside each corner lay 1-3 mm inside that wedge; the margin swept through it (R3a: 133
    / 396 corner crossings at a full blink, a 3 mm clearance did not clear them). Returns the new points."""
    pivot = np.asarray(centre, float) + np.asarray(gaze, float) * ahead
    axis = np.asarray(axis, float) / np.linalg.norm(axis)
    rel = lambda p: np.asarray(p, float) - pivot
    u = lambda p: rel(p) @ axis
    perp = lambda p: rel(p) - np.outer(u(p), axis)
    ou = np.abs(u(outer))
    orad = np.linalg.norm(perp(outer), axis=1)
    order = np.argsort(ou)
    xs, ys = ou[order], np.maximum.accumulate(orad[order][::-1])[::-1]     # the outline's radius, falling to the corner
    out = np.array(points, float)
    q = perp(out)
    r = np.linalg.norm(q, axis=1)
    want = np.interp(np.abs(u(out)), xs, ys, right=0.0) + gap
    front = q @ np.asarray(gaze, float) > 0
    if behind_from is not None:           # also behind the line, but only beside the corners (|u| past this)
        front |= np.abs(u(out)) > behind_from
    # only beside this eye: the line runs on past it, and the other eye's lids lie near its extension
    move = front & (r < want) & (r > 1e-9) & (np.abs(u(out)) < xs[-1] + 2 * gap)
    out[move] += q[move] / r[move, None] * (want[move] - r[move])[:, None]
    return out


def selftest():
    # a 6 x 4 grid of quads in x-z: the loop along its middle row, cut, gives two lips over one hole
    nx, nz = 6, 4
    pts = np.array([(x, 0.0, z) for z in range(nz + 1) for x in range(nx + 1)], float)
    at = lambda i, j: j * (nx + 1) + i
    quads = np.array([(at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)) for j in range(nz) for i in range(nx)])
    loop = edge_loop(quads, at(0, 2), at(1, 2), lambda v: True)
    assert loop == [at(i, 2) for i in range(nx + 1)], loop
    band, low = band_below(quads, loop, lambda q: pts[q][:, 2].mean() < 2)
    assert sorted(band.tolist()) == list(range(nx, 2 * nx)) and low.tolist() == [at(i, 1) for i in range(nx + 1)], (band, low)
    # a rim of 4 round a 1-quad patch inside a 3 x 3 grid: the spokes out are the outer ring's corners' neighbours
    g = np.array([(x, 0.0, z) for z in range(4) for x in range(4)], float)
    a4 = lambda i, j: j * 4 + i
    gq = np.array([(a4(i, j), a4(i + 1, j), a4(i + 1, j + 1), a4(i, j + 1)) for j in range(3) for i in range(3)])
    try:
        ring_inside(gq, [a4(1, 1), a4(2, 1), a4(2, 2), a4(1, 2)])
        raise AssertionError("a corner rim vertex has two spokes out: must raise")
    except ValueError:
        pass
    assert np.allclose(opening_mm((60.0, 40.0), 0.5, 2.0), (7.5, 5.0))
    ta, tb = eye_angles(9.0, 5.0, 5.0)
    assert abs(ta - np.arcsin(0.5)) < 1e-12 and ta == tb
    # a flew hanging 17 mm over the jaw at z 225 (the French Bulldog's front profile), and a flush one
    zs = np.arange(200.0, 240.0, 2.0)
    assert overhang_edge(zs, np.where(zs < 225, 40.0, 23.0)) == (13, 226.0)
    assert overhang_edge(zs, np.where(zs < 225, 24.0, 23.0)) is None
    assert follow_z(241.0, 241.0, 227.0, (10, 20)) == 227.0 and follow_z(216.0, 241.0, 227.0, (10, 20)) == 216.0
    col = [follow_z(z, 241.0, 227.0, (10, 20)) for z in np.arange(210.0, 270.0, 1.0)]
    assert (np.diff(col) > 0).all() and col[-1] == 269.0
    rings = cavity_rings(np.array([[-5, -10, 0], [5, -10, 0], [5, -10, -1], [-5, -10, -1]], float), 2, 0.0, 0.0, [(0.5, 2, -3, 0.8)])
    assert np.allclose(rings[0][:, 2], (2, 2, -3.5, -3.5)) and (np.abs(rings[0][:, 0]) < 5).all() and (rings[0][:, 1] > -10).all()
    t = tongue_rings([(0.0, 0.0, 4.0, 2.0)])[0]
    assert t.shape == (8, 3) and np.isclose(np.abs(t[:, 0]).max(), 4.0) and np.isclose(np.abs(t[:, 2]).max(), 2.0)
    # a lid outline 6 mm out at the middle, 0 at the corner (u 10): a point in front, 2 mm from the line at u 8, is
    # pushed to the outline there + gap; one behind the line and one outside the outline stay
    ring = np.array([(0, 0, 6.0), (5, 0, 4.0), (10, 0, 0.0), (-5, 0, 4.0), (-10, 0, 0.0)])
    got = set_back([(8, 0, 2.0), (8, 0, -2.0), (8, 0, 9.0)], ring, (0, 0, 0), (0, 0, 1.0), (1, 0, 0), 0.0, 1.0)
    assert np.allclose(got[0], (8, 0, 1.6 + 1.0)) and np.allclose(got[1], (8, 0, -2.0)) and np.allclose(got[2], (8, 0, 9.0)), got
    print("face_cut selftest ok")


if __name__ == "__main__":
    selftest()
