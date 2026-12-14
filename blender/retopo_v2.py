"""RETOPO V2 - the pure rules of retopologising a breed's HEAD from its own raw multiview target (plan step R1,
DECISIONS D-HEAD-RETOPO). numpy only, no bpy. `retopo_head.py` (Blender) calls these; `python blender/retopo_v2.py`
is the selftest.

  box_grid      the head's start: a quad box (cells per axis), every vertex's X mirror exact.
  block         the w x h quads of one cube face round a cell (the neck's hole, an eye's patch).
  cut           drop quads, keep the vertex order of what stays; rim_loop orders a hole's rim.
  inset         one ring of quads just inside a patch's rim: the loops round an eye that R2 opens along.
  pair_rim      turns a hole's rim to pair slot by slot with the body's neck ring (welded by index, no seam).
  ear_grid      an ear piece's quads: rows of a flat tube (front then back), both ends closed by a strip.
  symmetrize    every vertex the mean of itself and its mirror's reflection; the midline at x = 0.
  open_edges    edges not used by exactly two quads (0 = watertight); inverted_edges (0 = one winding).
Traps:
  - The box's vertex keys are rounded positions, so its mirror is exact only while the construction is
    symmetric: block() on the left eye and mirror_quads() for the right keep it so; a block picked again by
    position on the right side would differ by a cell where the eye sits on a cell edge.
  - inset() needs a patch with ONE rim loop (a disk); a block on a cube face always is one.
"""
import numpy as np

FACES = (  # cube face: (normal axis, sign, u axis, v axis), u x v = outward normal
    (0, 1, 1, 2), (0, -1, 2, 1), (1, 1, 2, 0), (1, -1, 0, 2), (2, 1, 0, 1), (2, -1, 1, 0))


def box_grid(counts, bunch=(1.0, 1.0, 1.0)):
    """(points (V,3) on the box [-1, 1]^3, quads (F,4) wound outward, cells (F,3) = (face, i, j)).
    counts = cells along (x, y, z); face f's grid runs counts[u] x counts[v] over its (u, v) axes (FACES).
    Spacing along axis k is sign(t) |t| ** bunch[k] (1 = uniform; > 1 packs cells to the middle, where the
    face's eyes, nose and mouth are); shared edge vertices merged. Why a box and not a sphere: the head's front face is then an
    orthographic front view of the face (a cell's place is its x, z), so an eye's patch is picked by its x, z."""
    keys, points, quads, cells = {}, [], [], []

    def vid(p):
        k = tuple(np.round(p, 9))
        if k not in keys:
            keys[k] = len(points)
            points.append(np.array(p, float))
        return keys[k]
    for f, (ax, sign, ua, va) in enumerate(FACES):
        spaced = lambda k: (lambda t: np.sign(t) * np.abs(t) ** bunch[k])(np.linspace(-1, 1, counts[k] + 1))
        tu, tv = spaced(ua), spaced(va)
        grid = np.empty((len(tu), len(tv)), int)
        for i, u in enumerate(tu):
            for j, v in enumerate(tv):
                p = np.zeros(3)
                p[ax], p[ua], p[va] = sign, u, v
                grid[i, j] = vid(p)
        for i in range(len(tu) - 1):
            for j in range(len(tv) - 1):
                quads.append((grid[i, j], grid[i + 1, j], grid[i + 1, j + 1], grid[i, j + 1]))
                cells.append((f, i, j))
    points, quads = np.array(points), np.array(quads)
    out = np.einsum("ij,ij->i", np.cross(points[quads[:, 1]] - points[quads[:, 0]], points[quads[:, 2]] - points[quads[:, 0]]),
                    points[quads].mean(1))
    quads[out < 0] = quads[out < 0][:, ::-1]
    return points, quads, np.array(cells)


def mirror_map(points, tol=1e-6):
    """Index of each point's X mirror; raises if one has none (the construction was not symmetric)."""
    flipped = points * (-1, 1, 1)
    d = np.linalg.norm(points[None, :, :] - flipped[:, None, :], axis=2) if len(points) < 4000 else None
    if d is None:
        raise ValueError("mirror_map: too many points for the dense search")
    m = d.argmin(1)
    if d[np.arange(len(points)), m].max() > tol:
        raise ValueError(f"mirror_map: a point has no mirror (worst {d[np.arange(len(points)), m].max():.2e})")
    return m


def block(cells, face, i0, j0, w, h):
    """Quad indices of the w x h cells of `face` from cell (i0, j0); raises if it leaves the face."""
    on = cells[cells[:, 0] == face]
    nu, nv = on[:, 1].max() + 1, on[:, 2].max() + 1
    if i0 < 0 or j0 < 0 or i0 + w > nu or j0 + h > nv:
        raise ValueError(f"block: {w}x{h} at ({i0},{j0}) leaves face {face} ({nu}x{nv})")
    sel = (cells[:, 0] == face) & (cells[:, 1] >= i0) & (cells[:, 1] < i0 + w) & (cells[:, 2] >= j0) & (cells[:, 2] < j0 + h)
    return np.nonzero(sel)[0]


def mirror_quads(quads, region, mirror):
    """The quads that are the X mirror of `region` (by their vertex sets)."""
    index = {frozenset(q): k for k, q in enumerate(quads.tolist())}
    return np.array([index[frozenset(mirror[quads[k]].tolist())] for k in region])


def edge_faces(quads):
    """{(a, b) sorted: [quad ids]}."""
    out = {}
    for k, q in enumerate(quads.tolist()):
        for a, b in zip(q, q[1:] + q[:1]):
            out.setdefault((min(a, b), max(a, b)), []).append(k)
    return out


def rim_loop(quads, region):
    """The rim of a patch of quads, ordered so the patch is on the left walking it as the quads wind (one
    loop, else ValueError)."""
    inside = set(int(k) for k in region)
    nxt = {}
    for k in inside:
        q = quads[k].tolist()
        for a, b in zip(q, q[1:] + q[:1]):
            nxt[(a, b)] = True
    step = {a: b for (a, b) in nxt if (b, a) not in nxt}
    if not step:
        raise ValueError("rim_loop: the patch has no rim")
    start = next(iter(step))
    loop = [start]
    while step[loop[-1]] != start:
        loop.append(step[loop[-1]])
        if len(loop) > len(step):
            raise ValueError("rim_loop: the rim is not one loop")
    if len(loop) != len(step):
        raise ValueError("rim_loop: the patch has more than one rim loop")
    return np.array(loop)


def cut(points, quads, drop):
    """(points, quads, old->new index or -1) with the quads `drop` removed and unused points dropped,
    the rest keeping their order."""
    keep = np.ones(len(quads), bool)
    keep[np.asarray(drop, int)] = False
    quads = quads[keep]
    used = np.zeros(len(points), bool)
    used[quads.ravel()] = True
    new = np.full(len(points), -1)
    new[used] = np.arange(used.sum())
    return points[used], new[quads], new


def inset(points, quads, region, share):
    """One ring of quads inside the patch `region`'s rim: each rim vertex gets an inner copy `share` of the way
    to the patch's middle, the patch's quads take the copies, and a quad joins each rim edge to its copy.
    Returns (points, quads, inner rim). New quads go last, so earlier quad indices stay valid."""
    rim = rim_loop(quads, region)
    middle = points[np.unique(quads[region].ravel())].mean(0)
    copies = np.arange(len(points), len(points) + len(rim))
    swap = dict(zip(rim.tolist(), copies.tolist()))
    quads = quads.copy()
    for k in region:
        quads[k] = [swap.get(int(v), int(v)) for v in quads[k]]
    new_points = points[rim] + share * (middle - points[rim])
    ring = [(rim[i], rim[(i + 1) % len(rim)], copies[(i + 1) % len(rim)], copies[i]) for i in range(len(rim))]
    # the patch is on the left of the rim walk, so the ring quad runs the rim edge forward (a, b, b', a')
    return np.vstack([points, new_points]), np.vstack([quads, np.array(ring)]), copies


def pair_rim(rim_points, ring_points):
    """Shift (and maybe reverse) of a hole's rim so rim[k] pairs with ring[k]: the order nearest in total
    squared distance. Returns index array into the rim. Same count required."""
    n = len(ring_points)
    if len(rim_points) != n:
        raise ValueError(f"pair_rim: rim has {len(rim_points)} vertices, ring {n}")
    best = None
    for order in (np.arange(n), np.arange(n)[::-1]):
        for s in range(n):
            idx = np.roll(order, -s)
            cost = ((rim_points[idx] - ring_points) ** 2).sum()
            if best is None or cost < best[0]:
                best = (cost, idx)
    return best[1]


def ear_grid(rows, cols):
    """Quads of an ear piece with `rows` rings of 2*cols vertices (ring r: front 0..cols-1 left to right, then
    back cols-1..0), ring r's vertices at r*2*cols. Each end is closed by a strip of cols-1 quads joining front
    j to back j (a flat tube pinched shut, no pole). Winding: outward when the front faces the viewer, the
    columns run left to right and the rings go up (retopo_head lays them that way)."""
    m = 2 * cols
    at = lambda r, k: r * m + (k % m)
    quads = [(at(r, k), at(r, k + 1), at(r + 1, k + 1), at(r + 1, k)) for r in range(rows - 1) for k in range(m)]
    back = lambda r, j: at(r, m - 1 - j)
    top, bot = rows - 1, 0
    quads += [(at(top, j), at(top, j + 1), back(top, j + 1), back(top, j)) for j in range(cols - 1)]
    quads += [(at(bot, j + 1), at(bot, j), back(bot, j), back(bot, j + 1)) for j in range(cols - 1)]
    return np.array(quads)


def symmetrize(points, mirror):
    """Each point the mean of itself and its mirror's reflection: exact X symmetry, midline at x = 0."""
    return 0.5 * (points + points[mirror] * (-1, 1, 1))


def open_edges(quads):
    """Edges used by other than two quads (0 = watertight and manifold)."""
    return sum(1 for f in edge_faces(quads).values() if len(f) != 2)


def inverted_edges(quads):
    """Edges two quads run the same way (0 = one consistent winding)."""
    seen = {}
    for q in quads.tolist():
        for a, b in zip(q, q[1:] + q[:1]):
            seen[(a, b)] = seen.get((a, b), 0) + 1
    return sum(1 for c in seen.values() if c > 1)


def neighbours(quads, count):
    """[set of edge neighbours] per vertex."""
    nb = [set() for _ in range(count)]
    for q in quads.tolist():
        for a, b in zip(q, q[1:] + q[:1]):
            nb[a].add(b)
            nb[b].add(a)
    return nb


def selftest():
    p, q, c = box_grid((6, 4, 6))
    assert len(q) == 2 * (36 + 24 + 24) and len(p) == len(q) + 2 and open_edges(q) == 0 and inverted_edges(q) == 0
    m = mirror_map(p)
    assert np.allclose(p[m] * (-1, 1, 1), p)
    hole = block(c, 2, 1, 1, 4, 4)   # +Y face: (u, v) = (z, x)
    p2, q2, new = cut(p, q, hole)
    rim = rim_loop(q, np.setdiff1d(np.arange(len(q)), hole))
    assert len(rim) == 16 and open_edges(q2) == 16
    eye = block(c, 3, 0, 2, 2, 3)
    p3, q3, inner = inset(p, q, eye, 0.3)
    assert len(inner) == 10 and len(q3) == len(q) + 10 and open_edges(q3) == 0 and inverted_edges(q3) == 0
    right = mirror_quads(q, eye, m)
    assert set(right.tolist()).isdisjoint(eye.tolist())
    ring = np.array([[np.cos(a), np.sin(a), 0] for a in np.linspace(0, 2 * np.pi, 8, endpoint=False)])
    idx = pair_rim(np.roll(ring[::-1], 3, 0), ring)
    assert np.allclose(np.roll(ring[::-1], 3, 0)[idx], ring)
    g = ear_grid(5, 4)
    assert len(g) == 4 * 8 + 2 * 3 and open_edges(g) == 0 and inverted_edges(g) == 0
    s = symmetrize(p * (1.01, 1, 1) + (0.001, 0, 0), m)
    assert np.allclose(s[m] * (-1, 1, 1), s)
    print("retopo_v2 selftest ok")


if __name__ == "__main__":
    selftest()
