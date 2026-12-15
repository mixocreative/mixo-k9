"""MOUTH GEOMETRY - the pure rules of mouth_from_cut.py (research/mouth-part-contract.md, "The short path"). numpy only;
`python mouth_geometry.py` runs the selftest. mouth_from_cut.py does the Blender side.

Job: from the quads of a head with ONE hole (the owner's cut) give: the hole's border as an ordered, mirror-checked
ring (find_hole, lip_ring), the points of the two lip-roll loops and the cavity rings grown inward from it (ring_points,
face_cut.cavity_rings' rule), the quads that join them and close the throat (strip, cap_throat), and the tongue
(tongue_stations, tongue_shell). Nothing here knows Blender: ids are mesh vertex ids, new points are numbered on.
Traps:
  - A hole in an all-quad mesh has an EVEN border (4 x deleted quads = border + 2 x inner edges), but a symmetric border
    has 2 midline vertices, so each half holds n1 = (m - 2) / 2 side vertices, odd or even. cap_throat fills each half with
    a ladder of quads, adding one midline vertex when n1 is odd: a quad cap cannot be mirrored across the midline otherwise.
  - Ring k of the cavity keeps the border's slot order (ring[i] grows from border[i]); the two corner slots belong to both
    lips, so their palate / floor offset is the mean of the two.
  - Border points are mirrored to 1e-3 mm only; the midline vertices are taken at |x| < 1e-3.
"""
import importlib.util
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, *path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, *path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fc = load("face_cut", "face_cut.py")
cage_v2 = load("cage_v2", "base_v2", "cage_v2.py")

MIRROR_TOL = 1e-3          # mm: a border vertex's mirror image must be a border vertex this close
# face_cut.cavity_rings steps (t, palate up, floor, narrow): the lip roll's two loops, then the cavity's two rings (the last is
# the throat). retopo_face.CAVITY's tuned shape (narrowing to the throat, floor 0.5 mm down), but the steps are spaced wider
# and the rolls take no height offset. Trap (Labrador cut, Multires level 2): rolls at t 0.05 / 0.12 with offsets of 2-3 mm
# made slivers that fold through each other once subdivided (98 crossings among the mouth's own faces, none on the cage);
# 0.2 / 0.4 with none: 0.
ROLL = ((0.2, 0.0, 0.0, 0.97), (0.4, 0.0, 0.0, 0.93))
CAVITY = ((0.6, 3.0, 0.5, 0.8), (0.85, 4.0, 0.5, 0.6))
# jaw weight depth of each ring, face_rig_v2's mouth.upper values: the lip and first roll 1, then 0.6 / 0.3 / 0.1 back to the
# throat (THROAT keys 0.3 and 0.1 are the two back palate rings)
DEPTH = (1.0, 1.0, 0.6, 0.3, 0.1)
DEPTH_MIN = 60.0           # mm: the mouth corners lie at least this far behind the hole's front, in the mouth's frame (the cavity
                           # then reaches 0.7 of it, face_cut.THROAT_Y). A hole cut across a slope has its corners level with its
                           # front, so the scripted mouth's own rule (corners well behind the lips) would give a cavity of no depth.
# retopo_face's TONGUE_*, see cut_mouth, but the tongue stops earlier (shares 0.3-0.6, not 0.4-0.8 of the way from the front roll
# to the throat): its back end touched the throat's cap (18 / 54 tongue-skin crossings on the Labrador / French Bulldog cut).
TONGUE_LIFT, TONGUE_SHARE, TONGUE_HALF, TONGUE_WIDTH = 0.6, (0.3, 0.6), 1.0, 0.35


def boundary_loops(quads):
    """Closed loops (vertex id lists) of the edges that belong to exactly one quad. ValueError on a non-manifold boundary
    (a vertex with more than two boundary edges, or an edge in 3+ faces)."""
    count = {}
    for q in quads:
        for a, b in zip(q, np.roll(q, -1)):
            e = frozenset((int(a), int(b)))
            count[e] = count.get(e, 0) + 1
    if any(n > 2 for n in count.values()):
        raise ValueError("an edge belongs to more than two faces: the cut left non-manifold geometry")
    nb = {}
    for e, n in count.items():
        if n == 1:
            a, b = tuple(e)
            nb.setdefault(a, []).append(b)
            nb.setdefault(b, []).append(a)
    if any(len(v) != 2 for v in nb.values()):
        raise ValueError("the hole's border touches itself (a vertex with 3+ border edges): delete whole faces so the hole is one disk")
    seen, loops = set(), []
    for start in nb:
        if start in seen:
            continue
        loop = [start]
        seen.add(start)
        while True:
            nxt = [x for x in nb[loop[-1]] if x not in seen]
            if not nxt:
                break
            loop.append(nxt[0])
            seen.add(nxt[0])
        loops.append(loop)
    return loops


def find_hole(quads):
    """The one hole's border loop. ValueError, naming the count, when there are none or several."""
    loops = boundary_loops(quads)
    if len(loops) != 1:
        raise ValueError(f"found {len(loops)} holes in the head, not 1: " + ("delete the faces inside the lip line" if not loops else
                         "a hole is each separate set of deleted faces; join them or undo the extra ones (border sizes " + str([len(l) for l in loops]) + ")"))
    return loops[0]


def lip_ring(co, loop):
    """The border ordered for the cavity: (ring [R corner, upper arc..., L corner, lower arc...], n_upper, info).
    Corners = the border's furthest vertices out along +-x (R is the x < 0 one); the upper arc is the one whose midline
    vertex is higher. ValueError unless the border is mirror-symmetric (every vertex has its x-mirror on it, exactly 2
    on the midline). info: midHi / midLo (ring slots of the midline vertices)."""
    co = np.asarray(co, float)
    loop = list(loop)
    pts = co[loop]
    for i, p in enumerate(pts):
        if np.linalg.norm(pts - p * (-1, 1, 1), axis=1).min() > MIRROR_TOL:
            raise ValueError(f"the hole is not mirror-symmetric: border vertex {loop[i]} at {np.round(p, 2).tolist()} has no mirror on the border (cut with X-mirror on)")
    mid = {i for i, p in enumerate(pts) if abs(p[0]) < MIRROR_TOL}
    if len(mid) != 2:
        raise ValueError(f"the hole's border crosses the midline at {len(mid)} vertices, not 2: the cut must be one symmetric disk")
    m = len(loop)
    r = int(np.argmin(pts[:, 0]))
    walk = [(r + k) % m for k in range(m)]
    far = walk.index(int(np.argmin(np.linalg.norm(pts - pts[r] * (-1, 1, 1), axis=1))))
    a, b = walk[:far + 1], walk[far:] + [r]                      # R -> L through one midline vertex, L -> R through the other
    height = lambda arc: max(pts[i][2] for i in arc if i in mid)
    order = a + b[1:-1] if height(a) >= height(b) else b[::-1] + a[::-1][1:-1]
    n_upper = len(a) if height(a) >= height(b) else len(b)
    ring = [loop[i] for i in order]
    info = {"midHi": next(k for k, i in enumerate(order[:n_upper]) if i in mid), "midLo": n_upper + next(k for k, i in enumerate(order[n_upper:]) if i in mid)}
    return ring, n_upper, info


def hole_normal(points, vertex_normals):
    """The hole's outward normal: the plane through the border points (smallest singular vector), signed to agree with the
    border's mean vertex normal, x zeroed (a mirrored hole faces along the midline). Why not the mean vertex normal alone: on a
    hole cut across a ridge (a smile-shaped slit round the French Bulldog's flews) the normals on its two edges cancel."""
    p = np.asarray(points, float)
    n = np.linalg.svd(p - p.mean(axis=0))[2][2]
    n = n if n @ np.asarray(vertex_normals, float).mean(axis=0) >= 0 else -n
    n[0] = 0.0
    return n / np.linalg.norm(n)


def mouth_frame(outward):
    """3 x 3 rotation about x taking the hole's outward normal (x ignored) to -y, the direction face_cut.cavity_rings assumes the
    mouth faces (nose toward -y, palate toward +z). local = frame @ p; global = frame.T @ local. Why: the cavity grows INWARD
    from the lips, and on the Labrador the owner's hole is on the muzzle's underside, where inward is up, not back (D-MUZZLE-1)."""
    o = np.array([outward[1], outward[2]], float)
    phi = np.pi - np.arctan2(o[1], o[0])
    c, s = np.cos(phi), np.sin(phi)
    return np.array([[1.0, 0, 0], [0, c, -s], [0, s, c]])


SMOOTH = 3                 # passes of 1-2-1 over the border points before the rings are grown from them (corners held)


def ring_points(ring_xyz, n_upper, frame, steps=ROLL + CAVITY, smooth=SMOOTH):
    """[points (m, 3)] for each step grown inward from the border points (face_cut.cavity_rings, worked in the mouth's own
    frame, from the border smoothed `smooth` passes: a ragged border's wiggles would fold the rolls through each other). The corner slots (0 and n_upper - 1) take the mean of the palate and floor offset: they are both lips'."""
    local = np.asarray(ring_xyz, float) @ frame.T
    grown = local.copy()
    for _ in range(smooth):
        blur = 0.25 * np.roll(grown, 1, axis=0) + 0.5 * grown + 0.25 * np.roll(grown, -1, axis=0)
        blur[[0, n_upper - 1]] = grown[[0, n_upper - 1]]
        grown = blur
    corner_y, lip_z = max(float(local[0][1]), float(local[:, 1].min()) + DEPTH_MIN), float(local[:, 2].mean())
    up = fc.cavity_rings(grown, n_upper, corner_y, lip_z, steps)
    down = fc.cavity_rings(grown, 0, corner_y, lip_z, steps)
    for u, d in zip(up, down):
        for c in (0, n_upper - 1):
            u[c] = 0.5 * (u[c] + d[c])
    return [u @ frame for u in up]


def strip(a, b):
    """Quads joining ring a to ring b slot by slot (both cyclic, same length)."""
    n = len(a)
    return [(a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]) for i in range(n)]


def cap_throat(ring, points, info, first_id):
    """Close the cyclic `ring` (ids; `points` their xyz) with quads, mirrored across x = 0. Returns (new points, quads); a new
    point gets id first_id + k. Each half (x < 0, x > 0) is the polygon [midHi, its side vertices, midLo (, X)] laddered
    with rungs P[i]-P[N-1-i]; X is one new midline vertex when the half would be odd (see Traps)."""
    m = len(ring)
    pts = np.asarray(points, float)
    hi, lo = info["midHi"], info["midLo"]

    def run(step):
        out, i = [hi], hi
        while i != lo:
            i = (i + step) % m
            out.append(i)
        return out
    a, b = run(1), run(-1)
    halves = (a, b) if pts[a[1]][0] < 0 else (b, a)
    new_pts = [0.5 * (pts[hi] + pts[lo])] if len(a) % 2 else []
    quads = []
    for half in halves:
        poly = [ring[i] for i in half] + ([first_id] if new_pts else [])
        n = len(poly)
        quads += [(poly[i], poly[i + 1], poly[n - 2 - i], poly[n - 1 - i]) for i in range(n // 2 - 1)]
    return new_pts, quads


def tongue_stations(floor_mid, floor_x_span, width_share=TONGUE_WIDTH):
    """Stations (y, z, half width, half thickness) of the tongue, back to front, from the cavity floor's midline points
    `floor_mid` (k, 3) ordered lip first (retopo_face.cut_mouth's rule): from TONGUE_SHARE[1] down to [0] of the way from the
    first cavity ring's y to the last ring's y, its underside TONGUE_LIFT over the floor, width `width_share` of the floor's
    half width (floor_x_span = the floor's x range)."""
    floor_mid = np.asarray(floor_mid, float)
    front_y, back_y = floor_mid[1, 1], floor_mid[-1, 1]
    order = np.argsort(floor_mid[:, 1])
    out = []
    for share in np.linspace(TONGUE_SHARE[0], TONGUE_SHARE[1], 5)[::-1]:
        y = front_y + share * (back_y - front_y)
        z = np.interp(y, floor_mid[order, 1], floor_mid[order, 2]) + TONGUE_HALF + TONGUE_LIFT
        out.append((y, z, 0.5 * floor_x_span * width_share * (0.8 + 0.2 * (1 - share)), TONGUE_HALF))
    return out


def tongue_shell(stations):
    """(points, quads) of the closed tongue: face_cut.tongue_rings rings joined, each end capped with a 2 x 2 grid."""
    cage = cage_v2.Cage()
    rings = []
    for pts in fc.tongue_rings(stations):
        rings.append(cage.grow(rings[-1], pts, "tongue")[0] if rings else cage.add(pts))
    cage.cap_grid(rings[0], 2, 2, "tongue", corner=1, bulge=(0, 3, 0))
    cage.cap_grid(rings[-1], 2, 2, "tongue", corner=1, bulge=(0, -3, 0))
    return np.array(cage.co), [tuple(f) for f in cage.faces if f is not None], rings


def open_edges(quads):
    """Edges used by exactly one quad (0 for a watertight set); edges used by 3+ count as open too."""
    count = {}
    for q in quads:
        for a, b in zip(q, np.roll(q, -1)):
            e = frozenset((int(a), int(b)))
            count[e] = count.get(e, 0) + 1
    return sum(1 for n in count.values() if n != 2)


def selftest():
    # a grid of quads in x-y (z = 0, x = -5..5): delete a symmetric hole, grow its rings, cap the throat, and the only open
    # edges left are the grid's own rim; every new point has its mirror. Border sizes 16 and 22: both halves' parities.
    nx, ny = 10, 6
    at = lambda i, j: j * (nx + 1) + i
    co = np.array([(i - nx / 2, j - ny / 2, 0.0) for j in range(ny + 1) for i in range(nx + 1)])
    grid = [(at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)) for j in range(ny) for i in range(nx)]
    parities = set()
    for cells in ({(i, j) for i in range(2, 8) for j in (2, 3)}, {(i, 2) for i in range(1, 9)} | {(i, 3) for i in range(2, 8)},
                  {(i, 2) for i in range(1, 9)} | {(i, 3) for i in range(2, 8)} | {(i, 1) for i in range(3, 7)}):
        keep = [q for k, q in enumerate(grid) if (k % nx, k // nx) not in cells]
        loop = find_hole([q for k, q in enumerate(grid) if (k % nx, k // nx) in cells])      # the deleted faces' own border
        ring, n_upper, info = lip_ring(co, loop)
        parities.add(((len(ring) - 2) // 2) % 2)
        allco, rings, quads = list(co), [ring], []
        for r in ring_points(co[ring], n_upper, np.eye(3)):
            rings.append(list(range(len(allco), len(allco) + len(r))))
            allco.extend(r)
            quads += strip(rings[-2], rings[-1])
        extra, cap = cap_throat(rings[-1], np.array(allco)[rings[-1]], info, len(allco))
        allco.extend(extra)
        every, A = keep + quads + cap, np.array(allco + extra[:0])
        assert all(len(q) == 4 for q in every)
        count = {}
        for q in every:
            for a, b in zip(q, np.roll(q, -1)):
                count[frozenset((int(a), int(b)))] = count.get(frozenset((int(a), int(b))), 0) + 1
        assert not [e for e, n in count.items() if n != 2 and not all(abs(A[v][0]) == 5 or abs(A[v][1]) == 3 for v in e)]
        assert max(count.values()) == 2
        for p in A[len(co):]:
            assert np.linalg.norm(A[len(co):] - p * (-1, 1, 1), axis=1).min() < 1e-9, p
    assert parities == {0, 1}, parities
    assert np.allclose(hole_normal([(-4, 0, 0), (4, 0, 0), (4, 0, -3), (-4, 0, -3)], [(0, -1, 0.2)] * 4), (0, -1, 0))
    assert np.allclose(mouth_frame((0, -1, 0)), np.eye(3)) and np.allclose(mouth_frame((0, 0, -1)) @ (0, 0, -1), (0, -1, 0))
    ring = np.array([[-4, 0, 0], [4, 0, 0], [4, 0, -1], [-4, 0, -1]], float)       # a mouth facing down: it must grow UP (+z), not back
    assert ring_points(ring, 2, mouth_frame((0, 0, -1)))[-1][:, 2].mean() > 0.0
    cube = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    for bad in (cube, [q for q in grid if q != grid[34]]):        # no hole; the grid's rim and a hole = 2 loops
        try:
            find_hole(bad)
            raise AssertionError("0 or 2 holes must raise")
        except ValueError:
            pass
    t = tongue_stations(np.array([[0, -10, 0], [0, -9, 1], [0, -5, 2], [0, 0, 2.0]]), 20.0)
    pts, quads, rings = tongue_shell(t)
    assert open_edges(quads) == 0 and len(rings) == 5 and len(quads) == 4 * 8 + 8, (open_edges(quads), len(quads))
    print("mouth_geometry selftest ok")


if __name__ == "__main__":
    selftest()
