"""FIT V2 - the pure numbers of fitting base mesh v2 to a breed (plan step 4). numpy only, no bpy.

`make_dog_v2.py` (Blender) calls these; `python blender/fit_v2.py` is the selftest.

  solve_fit     one uniform scale, a move and the fit-key mix that lay the base's smooth surface on the
                target: a bounded least squares, linear because a Catmull-Clark surface (and every shape
                key on it) is a linear function of the cage.
  similarity    the move, turn and uniform scale (Umeyama) as a 4x4 matrix: a part or an eye rides its ring
                with it, and so do the bones that turn it (the lid bones' pivot line must turn with the lids).
  harmonic      the moves of the free vertices of a mesh as the evened (Laplace) fill of the fixed ones': the
                face (mouth, lips, cavity, nose) goes where the conformed head skin round it went, smoothly, so
                two lips 2.5 mm apart move alike. An inverse-distance follow moved each lip by its own nearest skin
                and crossed them (dropped).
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


def apply(m, points):
    points = np.asarray(points, float)
    return points @ m[:3, :3].T + m[:3, 3]


def harmonic(moves, fixed, edges, rounds=400):
    """(n, 3) moves: the `fixed` rows kept, every other row the mean of its edge neighbours', evened until
    it settles (Jacobi). A vertex joined to nothing fixed keeps 0."""
    moves = np.asarray(moves, float).copy()
    free = ~np.asarray(fixed, bool)
    n = len(moves)
    degree = np.maximum(np.bincount(edges.ravel(), minlength=n), 1).astype(float)[:, None]
    for _ in range(rounds):
        total = np.zeros_like(moves)
        np.add.at(total, edges[:, 0], moves[edges[:, 1]])
        np.add.at(total, edges[:, 1], moves[edges[:, 0]])
        moves[free] = (total / degree)[free]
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
    # harmonic: a free vertex between two fixed ones takes their mean move
    e = np.array([[0, 1], [1, 2]])
    got = harmonic(np.array([[0, 0, 0], [9, 9, 9], [2, 0, 0.0]]), np.array([True, False, True]), e)
    assert np.allclose(got[1], [1, 0, 0]), got
    # shape_rings: a straight part laid on a longer, wider straight cloud reaches its tip and its width
    ring = np.array([[np.cos(a) * 4, np.sin(a) * 1, 0] for a in np.linspace(0, 2 * np.pi, 8, endpoint=False)])
    rings = [ring + (0, 0, z) for z in (0, 10, 20, 30)]
    cloud = np.array([[x, y, z] for z in np.linspace(0, 80, 60) for x in np.linspace(-10, 10, 7) for y in (-2, 2)])
    new, tip = shape_rings(rings, np.array([0, 0, 40.0]), np.zeros(3), cloud, np.full(4, 1.0))
    assert tip[2] > 75 and abs(np.ptp(new[3][:, 0]) - 18) < 3, (tip, np.ptp(new[3][:, 0]))
    assert np.ptp(new[2][:, 1]) >= 1.0 - 1e-9, "the thin axis is held at least `least`"
    print("fit_v2 selftest ok")


if __name__ == "__main__":
    selftest()
