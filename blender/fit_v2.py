"""FIT V2 - the pure numbers of fitting base mesh v2 to a breed (plan step 4). numpy only, no bpy.

`make_dog_v2.py` (Blender) calls these; `python blender/fit_v2.py` is the selftest.

  solve_fit     one uniform scale, a move and the fit-key mix that lay the base's smooth surface on the
                target: a bounded least squares, linear because a Catmull-Clark surface (and every shape
                key on it) is a linear function of the cage.
  similarity    the move, turn and uniform scale (Umeyama) as a 4x4 matrix: a part or an eye rides its ring
                with it, and so do the bones that turn it (the lid bones' pivot line must turn with the lids).
  follow        a free island (the tongue) moved by the inverse-distance mean of its nearest skin's moves.
  smooth_moves  the head's conform as one smooth field (bi-Laplacian least squares) that follows the target on
                the outer skin and carries the face's loops (lips, lids, cavity, nose) whole, so two lips 2.5 mm
                apart move alike. Replaced a Laplace fill of the inside only: the outer face, conformed vertex by
                vertex onto the target's wrinkles, still tore the lips (French Bulldog, 1,250 face crossings).
Traps:
  - solve_fit returns each key's value in [0, 1]. A .min and a .max of one slider may both come out > 0;
    the ridge keeps that small, and the conform after the fit does the rest.
  - A key value is b / a (a the scale): the solve is linear in (a, a * w), not in w.
"""
import numpy as np


def solve_fit(base, deltas, pairs, ridge=0.05, rounds=6, exclusive=()):
    """(scale, move (3,), weights (K,)) so that scale * (base + sum_k w_k deltas_k) + move lies on the
    target at the paired points, each w_k in [0, 1].
    base (n, 3) smooth points of the base at rest; deltas (K, n, 3) each fit key's move of them;
    pairs [(dog point index, target point (3,))]: both ways (dog to its nearest target point and target
    point to its nearest dog point) so the dog neither shrinks inside nor balloons round the target.
    ridge: penalty per key (in units of the pairs' mean squared move) against using keys it barely needs.
    exclusive: [(i, j)] key pairs of which only one may be on (a slider's .min and .max): after each solve
    the weaker of a pair that are both on is held at 0."""
    idx = np.array([i for i, _ in pairs])
    want = np.array([q for _, q in pairs], float)
    k = len(deltas)
    # unknowns: a, b_1..b_K (b = a * w), t_x, t_y, t_z; one row per point and axis
    cols = [base[idx].ravel()] + [d[idx].ravel() for d in deltas]
    eye = np.tile(np.eye(3), (len(idx), 1))
    A = np.column_stack(cols + [eye[:, 0], eye[:, 1], eye[:, 2]])
    y = want.ravel()
    scale_rows = np.sqrt(ridge * len(idx)) * np.mean([np.abs(d[idx]).mean() for d in deltas] or [1.0])
    fixed = {}                                         # key -> value it is held at (0 or 1) after clipping
    for _ in range(rounds):
        R = np.zeros((k, A.shape[1]))
        R[np.arange(k), 1 + np.arange(k)] = scale_rows
        AA, yy = np.vstack([A, R]), np.concatenate([y, np.zeros(k)])
        free = [c for c in range(A.shape[1]) if c - 1 not in fixed]
        rhs = yy.copy()
        # a held key: b_k = w_k * a is not linear in a alone, so it is moved over as a column on a
        hold = np.zeros(A.shape[0] + k)
        for key, w in fixed.items():
            hold += w * AA[:, 1 + key]
        AA2 = AA.copy()
        AA2[:, 0] += hold
        sol, *_ = np.linalg.lstsq(AA2[:, free], rhs, rcond=None)
        full = np.zeros(A.shape[1])
        full[free] = sol
        a = full[0]
        w = np.array([fixed.get(i, full[1 + i] / a) for i in range(k)])
        out = {i: float(np.clip(w[i], 0.0, 1.0)) for i in range(k) if i not in fixed and not 0.0 <= w[i] <= 1.0}
        for i, j in exclusive:
            if i not in fixed and j not in fixed and w[i] > 0 and w[j] > 0:
                out[i if w[i] < w[j] else j] = 0.0
        if not out:
            break
        fixed.update(out)
    w = np.clip(np.array([fixed.get(i, w[i]) for i in range(k)]), 0.0, 1.0)
    return float(a), full[-3:], w


def similarity(src, dst):
    """4x4 matrix of the move, turn and uniform scale that best lays points `src` on `dst` (Umeyama)."""
    src, dst = np.asarray(src, float), np.asarray(dst, float)
    a, b = src.mean(0), dst.mean(0)
    u, s, vt = np.linalg.svd((dst - b).T @ (src - a))
    d = np.diag([1, 1, np.sign(np.linalg.det(u @ vt))])
    turn = u @ d @ vt
    scale = (s * np.diag(d)).sum() / ((src - a) ** 2).sum()
    m = np.eye(4)
    m[:3, :3] = scale * turn
    m[:3, 3] = b - scale * turn @ a
    return m


def mirror_affine(src, dst, ridge=0.0):
    """4x4 of the affine map that best lays points `src` on `dst` and keeps the dog's mirror (X = 0) plane:
    x' = a x;  (y', z') = B (y, z) + t  (B any 2x2: length, height, shear and the head's pitch). `ridge` pulls
    a and B toward 1 and the identity (per point, in units of the points' spread).
    Why mirror-safe: a general affine fitted to sampled pairs (never exact mirror pairs) leans the head to one
    side; symmetrize then averages it into a pinch."""
    src, dst = np.asarray(src, float), np.asarray(dst, float)
    n = len(src)
    r = ridge * n
    a = (src[:, 0] @ dst[:, 0] + r * (src[:, 0] ** 2).mean()) / (src[:, 0] @ src[:, 0] + r * (src[:, 0] ** 2).mean())
    X = np.column_stack([src[:, 1], src[:, 2], np.ones(n)])
    spread = (X[:, :2] ** 2).mean()
    reg = np.diag([r * spread, r * spread, 0.0])
    want = np.array([[1.0, 0.0], [0.0, 1.0], [0.0, 0.0]]) * r * spread
    sol = np.linalg.solve(X.T @ X + reg, X.T @ dst[:, 1:] + want)     # (3, 2): rows y, z, 1
    m = np.eye(4)
    m[0, 0] = a
    m[1:3, 1:3] = sol[:2].T
    m[1:3, 3] = sol[2]
    return m


def follow(src, moves, dst, k=8):
    """(len(dst), 3) moves at `dst`: the inverse-square-distance mean of the moves of its k nearest `src` points
    (a point on a source takes its move exactly)."""
    src, moves, dst = (np.asarray(a, float) for a in (src, moves, dst))
    d = np.linalg.norm(dst[:, None] - src[None], axis=2)
    near = np.argsort(d, axis=1)[:, :k]
    w = 1.0 / np.maximum(np.take_along_axis(d, near, 1), 1e-9) ** 2
    return (w[:, :, None] * moves[near]).sum(1) / w.sum(1)[:, None]


def apply(m, points):
    points = np.asarray(points, float)
    return points @ m[:3, :3].T + m[:3, 3]


def smooth_moves(moves, free, weight, edges, stiffness):
    """(n, 3) moves with the `free` rows replaced by the smoothest field that follows them where `weight` > 0:
    argmin_u  sum_i weight_i |u_i - moves_i|^2 + stiffness * sum_j |(L u)_j|^2
    L the uniform graph Laplacian (u_j minus its edge neighbours' mean, a row for every vertex touching a free
    one), the rows that are not free held at their own move. Weight 0 everywhere is the bi-harmonic fill.
    Why (D-FIT-2, the face): drawn vertex by vertex onto the target, two lips 2.5 mm apart went to different
    wrinkles and crossed (French Bulldog 1,250 face crossings). A field this smooth moves neighbours alike, so the
    lip line, the lids and the cavity keep their shape; the target's fine detail goes to the Multires only.
    Trap: stiffness is in the units of the data (mm^2 against mm^2 of bend): a free island with no weight and no
    fixed neighbour is held by the tiny ridge only (it keeps ~0)."""
    moves = np.asarray(moves, float).copy()
    free = np.asarray(free, bool)
    n = len(moves)
    degree = np.maximum(np.bincount(edges.ravel(), minlength=n), 1).astype(float)
    touch = free.copy()
    touch[edges[free[edges].any(1)].ravel()] = True
    rows = np.nonzero(touch)[0]
    at = np.full(n, -1)
    at[rows] = np.arange(len(rows))
    L = np.zeros((len(rows), n))
    L[at[rows], rows] = 1.0
    for a, b in ((edges[:, 0], edges[:, 1]), (edges[:, 1], edges[:, 0])):
        keep = touch[a]
        np.add.at(L, (at[a[keep]], b[keep]), -1.0 / degree[a[keep]])
    A, c = L[:, free], L[:, ~free] @ moves[~free]
    w = np.asarray(weight, float)[free]
    lhs = np.diag(w + 1e-9) + stiffness * A.T @ A
    moves[free] = np.linalg.solve(lhs, w[:, None] * moves[free] - stiffness * A.T @ c)
    return moves


REACH = 3.0    # shape_rings: a section takes target points within this many catalogue ring radii of the path


def shape_rings(rings, tip, start, cloud, least, grow=1.0, bins=12, first_out=None):
    """An ear or tail part's rings laid along a target part (a point cloud): ring k goes to the same share
    of the target's length as of the part's, turned to the target's section there (its wide axis) and
    stretched to it (its two half extents, the smaller at least least[k] / 2). Returns (new rings, new tip).
    rings [(8, 3)] root to tip; tip (3,); start (3,) the socket's centre; cloud (m, 3) the target's part;
    least (len(rings),) mm, already a cage size; grow the cage's growth over its subdivided size.
    first_out: mm out from `start` along the target where ring 0 goes (the step-down band from the socket
    needs that room); None keeps ring 0 where it is and starts the path there.
    Each ring keeps its slot order and its points their place in its own frame: only the frame turns, each
    ring's wide axis signed like the ring before's, so the part cannot twist.
    Why sections by distance from the root: a part's sections are near-spheres round the root for an ear
    or a gently bent tail; a tail curled back over itself is not followed (it keeps its catalogue curl).
    Traps: with ring 0 kept, a path from the skin put ring 1 behind ring 0 and the band folded (1,880 pairs,
    French Bulldog); the catalogue's start (parts_v2.PART_FIT, 14 mm out on the French Bulldog) stood the ear
    on a collar, so the French Bulldog sets first_out."""
    cloud = np.asarray(cloud, float)
    first = np.asarray(rings[0], float).mean(0)
    if first_out is None:
        cloud = cloud[np.linalg.norm(cloud - start, axis=1) > np.linalg.norm(first - start)]
        start = first
    d = np.linalg.norm(cloud - start, axis=1)
    edges = np.linspace(0, d.max(), bins + 1)
    centres = [start] + [cloud[(d >= a) & (d < b)].mean(0) for a, b in zip(edges[:-1], edges[1:]) if ((d >= a) & (d < b)).sum() >= 3]
    path = np.array(centres + [cloud[np.argmax(d)]])
    if first_out is not None:
        # an erect ear is straight: the bin centres of a wide flap wander (the cloud's base takes in the skull's
        # curve) and the rings laid on them folded into each other (rings 1 to 4 crossed, French Bulldog)
        path = np.array([start, path[-1]])
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    old = np.array([r.mean(0) for r in rings] + [tip])
    old_arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(old, axis=0), axis=1))])
    share = old_arc / old_arc[-1]
    if first_out is not None:
        f0 = min(first_out / arc[-1], 0.5)
        share = f0 + share * (1 - f0)
    at = lambda f: np.array([np.interp(f * arc[-1], arc, path[:, i]) for i in range(3)])
    out = [] if first_out is not None else [np.asarray(rings[0], float)]
    prev_u, widths = None, []
    shape_rings.widths = widths                          # per laid ring (wide, thin) mm, for the build report
    for k in range(len(out), len(rings)):
        c_new = at(share[k])
        t_new = unit(at(min(share[k] + 0.05, 1)) - at(max(share[k] - 0.05, 0)))
        t_old = unit(old[min(k + 1, len(old) - 1)] - old[max(k - 1, 0)])
        turn = rotation_between(t_old, t_new)
        rel = (np.asarray(rings[k], float) - old[k]) @ turn.T          # the ring turned onto the new path
        rel -= np.outer(rel @ t_new, t_new)
        u, v = principal(rel, t_new)
        ru, rv = max(np.abs(rel @ u).max(), 1e-9), max(np.abs(rel @ v).max(), 1e-9)
        sec = cloud[np.abs((cloud - c_new) @ t_new) < max(arc[-1] / bins, 1e-6)] - c_new
        # only the part round the path: the slab near a tail's root takes in the rump (a 222 mm ring, Labrador)
        sec = sec[np.linalg.norm(sec, axis=1) < REACH * max(ru, rv) / grow]
        if len(sec) >= 5 and first_out is None:
            # a tail keeps its own ring's axes: the slab near a tail's root takes in the rump, whose spread
            # turned the ring flat and 224 mm wide (Labrador otter tail)
            U, V = u, v
            eu, ev = np.percentile(np.abs(sec @ U), 90) * grow, np.percentile(np.abs(sec @ V), 90) * grow
        elif len(sec) >= 5:
            U, _ = principal(sec, t_new)
            if U @ (u if prev_u is None else prev_u) < 0:
                U = -U
            V = unit(np.cross(t_new, U))                 # never flipped on its own: u, v -> U, V must stay a turn, not a mirror
            eu, ev = np.percentile(np.abs(sec @ U), 90) * grow, np.percentile(np.abs(sec @ V), 90) * grow
        else:
            U, V, eu, ev = u, v, ru, rv
        prev_u = U
        if eu < ev:
            eu = max(eu, least[k] / 2)
        else:
            ev = max(ev, least[k] / 2)
        out.append(c_new + np.outer((rel @ u) / ru * eu, U) + np.outer((rel @ v) / rv * ev, V))
        widths.append((round(2 * eu, 1), round(2 * ev, 1)))
    return out, path[-1]


EAR_SLOTS = np.radians(45.0 * (np.arange(8) + 1))   # parts_v2.EAR_ANGLES: slot i at 45 deg x (i + 1) round the section
EAR_SECTION = 6.0                                     # parts_v2's ear section: a rounded slab (2 would be an ellipse)


def outline_ear(old_rings, start, tip, back, side, heights, centres, halves, thick, cup):
    """An upright ear's rings drawn from its front-view outline (D-EAR-2, ear_shape.ear_profile's numbers):
    ring k at heights[k] of the way from `start` (the socket's centre on the skull) to `tip`, its middle
    centres[k] and its half width halves[k] (both shares of that length) across the ear, `thick[k]` mm through
    it, its two edges `cup[k]` mm forward of its middle (the opening faces -back). `side` +1 for the left ear
    (across points away from the head's middle, +X), -1 for the right. Returns (rings [(8, 3)], tip (3,)).
    Every ring is a plane at right angles to ONE axis, so bunched rings never cut each other (ear_shape's trap),
    and each takes the slot order of the ring before it (ring 0 that of old_rings[0], which the socket's
    step-down quads are joined to): see align_slots."""
    start, tip = np.asarray(start, float), np.asarray(tip, float)
    length = np.linalg.norm(tip - start)
    a = (tip - start) / length
    back = unit(np.asarray(back, float) - (np.asarray(back, float) @ a) * a)
    across = unit(np.cross(a, back))
    across *= side * (np.sign(across[0]) or 1.0)
    front = -back
    c, s = np.cos(EAR_SLOTS), np.sin(EAR_SLOTS)
    rings, before = [], np.asarray(old_rings[0], float)
    for k, h in enumerate(heights):
        half_w = halves[k] * length
        x = half_w * np.sign(c) * np.abs(c) ** (2 / EAR_SECTION)
        z = 0.5 * thick[k] * np.sign(s) * np.abs(s) ** (2 / EAR_SECTION) + cup[k] * (x / max(half_w, 1e-9)) ** 2
        centre = start + h * length * a + centres[k] * length * across
        ring = centre + np.outer(x, across) + np.outer(z, front)
        before = align_slots(ring, before)
        rings.append(before)
    return rings, tip


def align_slots(ring, like):
    """`ring`'s 8 slots re-ordered (either winding, any cyclic shift) so each lies most like the same slot of
    `like` round its own middle (both scaled to a unit mean radius)."""
    def norm(r):
        r = np.asarray(r, float) - np.mean(r, axis=0)
        return r / np.linalg.norm(r, axis=1).mean()
    b = norm(like)
    best = None
    for order in (list(range(8)), [0] + list(range(7, 0, -1))):
        for shift in range(8):
            cand = np.roll(np.asarray(ring, float)[order], -shift, axis=0)
            cost = ((norm(cand) - b) ** 2).sum()
            if best is None or cost < best[0]:
                best = (cost, cand)
    return best[1]


def unit(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-12)


def rotation_between(a, b):
    """The smallest turn taking unit a onto unit b (Rodrigues)."""
    a, b = unit(a), unit(b)
    v, c = np.cross(a, b), float(a @ b)
    if c < -0.999999:
        return -np.eye(3)
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + vx + vx @ vx / (1 + c)


def principal(rel, normal):
    """Two unit axes in the plane normal to `normal`: the ring's long axis and the one across it."""
    _, _, vt = np.linalg.svd(rel - rel.mean(0))
    u = unit(vt[0] - (vt[0] @ normal) * normal)
    return u, unit(np.cross(normal, u))


def selftest():
    rng = np.random.default_rng(1)
    base = rng.normal(size=(200, 3)) * 100
    deltas = rng.normal(size=(4, 200, 3)) * 10
    a, w, t = 0.6, np.array([0.3, 0.0, 1.0, 0.5]), np.array([5.0, -3.0, 2.0])
    target = a * (base + np.tensordot(w, deltas, 1)) + t
    got_a, got_t, got_w = solve_fit(base, deltas, list(enumerate(target)), ridge=0.0)
    assert abs(got_a - a) < 1e-6 and np.allclose(got_t, t, atol=1e-5) and np.allclose(got_w, w, atol=1e-6), (got_a, got_t, got_w)
    # a key the target asks for beyond 1 is held at 1, the rest still solved
    w2 = np.array([1.4, 0.2, 0.0, 0.0])
    got_a, _, got_w = solve_fit(base, deltas, list(enumerate(a * (base + np.tensordot(w2, deltas, 1)) + t)), ridge=0.0)
    assert got_w[0] == 1.0 and np.all((got_w >= 0) & (got_w <= 1)), got_w
    # a slider's .min and .max are never both on
    _, _, got_w = solve_fit(base, deltas, list(enumerate(a * (base + np.tensordot([0.5, 0.3, 0, 0], deltas, 1)) + t)), ridge=0.0, exclusive=[(0, 1)])
    assert min(got_w[0], got_w[1]) == 0.0, got_w
    # similarity: a turned, scaled, moved copy is found exactly
    th = 0.4
    rot = np.array([[np.cos(th), -np.sin(th), 0], [np.sin(th), np.cos(th), 0], [0, 0, 1]])
    moved = 1.7 * base @ rot.T + t
    assert np.allclose(apply(similarity(base, moved), base), moved, atol=1e-6)
    # follow: a point on a source takes its move; between two it takes a mean
    f = follow([[0, 0, 0], [10, 0, 0]], [[1, 0, 0], [3, 0, 0]], [[0, 0, 0], [5, 0, 0]], k=2)
    assert np.allclose(f, [[1, 0, 0], [2, 0, 0]], atol=1e-6), f
    # mirror_affine: a mirror-keeping stretch and pitch is found exactly; it never moves or leans X
    known = np.eye(4)
    known[0, 0], known[1:3, 1:3], known[1:3, 3] = 1.8, [[1.2, 0.3], [-0.2, 1.5]], [4.0, -7.0]
    got = mirror_affine(base, apply(known, base))
    assert np.allclose(got, known, atol=1e-9), got
    assert np.allclose(mirror_affine(base, moved)[0, 1:], 0), "x' depends on x only"
    # smooth_moves: with no weight the free middle of a chain whose ends move as a ramp fills the ramp ...
    chain = np.array([[i, i + 1] for i in range(10)])
    data = np.zeros((11, 3))
    data[:, 0] = np.arange(11.0)
    data[2:-2, 0] = 99.0                                        # ignored: weight 0
    free = np.zeros(11, bool)
    free[2:-2] = True
    got = smooth_moves(data, free, np.zeros(11), chain, 1.0)
    assert np.allclose(got[:, 0], np.arange(11.0), atol=1e-6), got[:, 0]
    # ... with weight and little stiffness it follows the data, and stiffer it evens an every-other zigzag
    zig = np.zeros((11, 3))
    zig[:, 0] = [0, 0] + [3.0 * (-1) ** i for i in range(7)] + [0, 0]
    loose = smooth_moves(zig, free, np.ones(11), chain, 1e-4)
    stiff = smooth_moves(zig, free, np.ones(11), chain, 10.0)
    assert np.allclose(loose[free], zig[free], atol=0.05), loose[:, 0]
    assert np.abs(np.diff(stiff[2:-2, 0])).max() < 0.2 * np.abs(np.diff(zig[2:-2, 0])).max(), stiff[:, 0]
    # shape_rings: a straight part laid on a longer, wider straight cloud reaches its tip and its width
    ring = np.array([[np.cos(a) * 4, np.sin(a) * 1, 0] for a in np.linspace(0, 2 * np.pi, 8, endpoint=False)])
    rings = [ring + (0, 0, z) for z in (0, 10, 20, 30)]
    cloud = np.array([[x, y, z] for z in np.linspace(0, 80, 60) for x in np.linspace(-10, 10, 7) for y in (-2, 2)])
    new, tip = shape_rings(rings, np.array([0, 0, 40.0]), np.zeros(3), cloud, np.full(4, 1.0))
    assert tip[2] > 75 and abs(np.ptp(new[3][:, 0]) - 18) < 3, (tip, np.ptp(new[3][:, 0]))
    assert np.ptp(new[2][:, 1]) >= 1.0 - 1e-9, "the thin axis is held at least `least`"
    # outline_ear: rings stand at their heights along start -> tip, as wide and thick as asked, slots as the old ring's
    old = [np.array([[np.cos(t) * 5, 0, 30 + np.sin(t)] for t in EAR_SLOTS])[np.roll(np.arange(8), 3)]]
    new, _ = outline_ear(old, np.zeros(3), np.array([0, 0, 100.0]), np.array([0, 1.0, 0]), 1, [0.1, 0.5],
                         [0.0, 0.05], [0.3, 0.2], [6.0, 4.0], [0.0, 0.0])
    assert np.allclose([r[:, 2].mean() for r in new], [10, 50]) and abs(np.ptp(new[0][:, 0]) - 60) < 1e-6, new[0]
    assert abs(np.ptp(new[1][:, 1]) - 4) < 1e-6 and abs(new[1][:, 0].mean() - 5) < 1e-3
    assert np.allclose(align_slots(old[0][::-1], old[0]), old[0]), "a reversed winding is turned back"
    print("fit_v2 selftest ok")


if __name__ == "__main__":
    selftest()
