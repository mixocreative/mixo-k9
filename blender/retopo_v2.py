"""RETOPO V2 - the pure rules of retopologising a breed's HEAD from its own raw multiview target (plan step R1,
DECISIONS D-HEAD-RETOPO). numpy only, no bpy. `retopo_head.py` (Blender) calls these; `python blender/retopo_v2.py`
is the selftest.

  box_grid      the head's start: a quad box (cells per axis), every vertex's X mirror exact.
  block         the w x h quads of one cube face round a cell (the neck's hole, an eye's patch).
  cut           drop quads, keep the vertex order of what stays; rim_loop orders a hole's rim.
  inset         one ring of quads just inside a patch's rim: the loops round an eye that R2 opens along.
  pair_rim      turns a hole's rim to pair slot by slot with the body's neck ring (welded by index, no seam).
  ear_grid      an ear piece's quads: rows of a flat tube (front then back), both ends closed by a strip.
  bat_ear_grid  a bat ear's grid from the front photo's outline: slanted root line, arched top (photo shares).
  drop_ear_mask a drop ear in a side depth map: where the skin stands off the skull filled in under it.
  drop_ear_frame a drop ear's root line and tip in that map (its grid is bat_ear_grid's, hanging down).
  turn_2d, fit_scale_shift   lay the photo's outline into the front view (its lean kept, sized on the target).
  fill_grid, smooth_grid     a grid's missing cells filled from neighbours; noise evened out.
  fit_grid      a grid's values as one low-degree polynomial surface (the ear's bowl and thickness, unnoised).
  harmonic_fill a membrane over held vertices (the smooth skull the head is fitted to under each ear).
  sheet_normals the through-direction of a grid taken as one sheet (where an ear's back is laid).
  near_weight   1 near, 0 far, smooth between: where the head takes its fit on the skull under the ears.
  ear_least, ear_shell       the print rule's thickness per ear point; front and back grids in ear_grid order.
  mirror_similarity  scale, pitch and move (no roll, no yaw, no sideways move) laying a head on another:
                the mv head onto the fitted body's head (mv_head_target.py); the mirror plane stays x = 0.
  neck_ease     moves that carry a head's neck out (or in) to the body's ring it is welded to, fading forward.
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


def bat_ear_grid(rows, cols, heights, centres, halves, root_in, root_out, top, arch, blend=0.35):
    """A bat ear's grid in the photo's share space (ear_shape.ear_profile: `up` along the root-line-middle -> tip
    axis, `across` away from the head's middle, both in shares of that length), from its root line to its top.
    Returns (points (rows, cols, 2) as (across, up), above (rows, cols): each point's share of its column's
    root-to-top height). Column j is the fraction u_j in [-1, 1] across the outline's width at its height
    (centres +- halves, read at `heights`); it starts on the root line, which runs straight from `root_in` (the
    crotch, (across, up), u = -1) to `root_out` (u = +1), and ends at `top - arch * u_j ** 2`, so the top ring
    is an arch (a level top ring subdivided to a flat-topped paddle). Over the lowest `blend` of each column the
    width eases from the root line's ends to the outline's (the outline read at the root line's height takes in
    head pixels past the outer root: there the ear stood 9 mm out of the temple).
    Why per-column bottoms: a bat ear's root line slants down the skull's side (the photo's outer root lies a
    quarter of the length below the crotch); one level bottom row either floated the outer corner over the
    sloping skull or, sunk deep enough, stood out of the temple as a lump."""
    u = np.linspace(-1.0, 1.0, cols)
    root = root_in[1] + (u + 1) / 2 * (root_out[1] - root_in[1])
    tops = top - arch * u ** 2
    t = np.linspace(0.0, 1.0, rows)[:, None]
    s = root + t * (tops - root)
    ctr, half = np.interp(s, heights, centres), np.interp(s, heights, halves)
    w = np.clip(t / blend, 0, 1)
    w = w * w * (3 - 2 * w)
    lo, hi = root_in[0] + w * (ctr - half - root_in[0]), root_out[0] + w * (ctr + half - root_out[0])
    return np.stack([lo + (u + 1) / 2 * (hi - lo), s], -1), np.broadcast_to(t, s.shape).copy()


def grow_mask(mask, steps):
    """`mask` (rows, cols) grown by `steps` cells (4-neighbour dilation)."""
    m = np.asarray(mask, bool).copy()
    for _ in range(steps):
        p = np.pad(m, 1)
        m = m | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    return m


def component(mask, seed):
    """The cells of `mask` 4-connected to any `seed` cell (flood fill)."""
    mask, out = np.asarray(mask, bool), np.zeros(np.shape(mask), bool)
    todo = [tuple(c) for c in np.argwhere(mask & seed)]
    for c in todo:
        out[c] = True
    while todo:
        r, k = todo.pop()
        for rr, kk in ((r + 1, k), (r - 1, k), (r, k + 1), (r, k - 1)):
            if 0 <= rr < mask.shape[0] and 0 <= kk < mask.shape[1] and mask[rr, kk] and not out[rr, kk]:
                out[rr, kk] = True
                todo.append((rr, kk))
    return out


def drop_ear_mask(outer, under, valid, free, grow=25, rise=3.0, rounds=6):
    """A drop ear in a side depth map (rows z, cols y, values: how far out the skin is): (mask, skull).
    `outer` the first skin a ray from the side meets; `under` the skin it meets past the ear where the flap hangs
    free (`free` cells: ray in, out, in again); `valid` the head's cells. The skull under the ear is unknown where
    the ear is fused to the cheek (Hunyuan fills it): it is a membrane (fill_grid) over the cells round the ear,
    the free cells' cheek held. The ear is the cells standing `rise` mm off that skull, 4-connected to the free
    flap (the largest such piece); rounds of membrane and mask, starting from the free flap grown by `grow` cells.
    Trap: started from the free flap alone, the fused top half of the ear was held as skull, the membrane rose
    to meet it, and the ear came out a third short; started wide, each round only gives back skull."""
    outer, valid, free = np.asarray(outer, float), np.asarray(valid, bool), np.asarray(free, bool) & valid
    known = np.where(free, under, outer)
    mask = grow_mask(free, grow) & valid
    skull = outer
    for _ in range(rounds):
        hold = (valid & ~mask) | free
        skull = fill_grid(np.where(hold, known, 0.0), hold, rounds=3000)
        mask = largest(component(valid & (outer - skull > rise), free))
    return mask, np.where(valid, skull, 0.0)


def largest(mask):
    """The largest 4-connected piece of `mask`. Why: the lips hang free too (Labrador flews: in, out, in again),
    and the ear's tip was read at the flews' corner."""
    out, left = np.zeros(np.shape(mask), bool), np.asarray(mask, bool).copy()
    while left.any():
        piece = component(left, np.arange(left.size).reshape(left.shape) == np.flatnonzero(left)[0])
        if piece.sum() > out.sum():
            out = piece
        left &= ~piece
    return out


def drop_ear_frame(mask, root_share=0.08):
    """A hanging ear's (tip, root_front, root_back) as (col, row) cells of its side mask (rows up): the tip the
    mean of the mask's cells (within 2) farthest from the middle of its top tenth; the root line square to that axis `root_share` of
    the axis's length below the mask's top, its ends the mask's ends there (front = smaller col: the nose is
    toward the smaller col). Why a chord below the top and not the top itself: the cap above it is the fold over
    the root, which lies on the skull; the ear piece's root is sunk into the head there."""
    rows, cols = np.nonzero(mask)
    q = np.stack([cols, rows], 1).astype(float) + 0.5
    top = q[rows >= rows.max() - 0.1 * np.ptp(rows)].mean(0)
    far = np.linalg.norm(q - top, axis=1)
    tip = q[far > far.max() - 2.0].mean(0)                 # a round tip has no one farthest cell
    axis = (tip - top) / np.linalg.norm(tip - top)
    along = (q - tip) @ -axis
    level = along.max() - root_share * np.ptp(along)
    band = q[np.abs(along - level) < 1.0]
    across = np.array([-axis[1], axis[0]])
    w = band @ across
    ends = band[[np.argmin(w), np.argmax(w)]]
    front, back = sorted(ends, key=lambda p: p[0])
    return tip, front, back


def turn_2d(points, angle):
    """(..., 2) points turned by `angle` (radians, counter-clockwise)."""
    c, s = np.cos(angle), np.sin(angle)
    p = np.asarray(points, float)
    return np.stack([c * p[..., 0] - s * p[..., 1], s * p[..., 0] + c * p[..., 1]], -1)


def fit_scale_shift(src, dst):
    """(scale, shift) with dst ~ scale * src + shift in least squares (no turn: the photo keeps its own lean)."""
    src, dst = np.asarray(src, float), np.asarray(dst, float)
    a, b = src - src.mean(0), dst - dst.mean(0)
    scale = float((a * b).sum() / (a * a).sum())
    return scale, dst.mean(0) - scale * src.mean(0)


def fit_grid(values, valid, deg_u=2, deg_t=3):
    """`values` (rows, cols) replaced by the least-squares polynomial in (u across [-1, 1], t up [0, 1]) of
    degree deg_u x deg_t through the valid cells, evaluated on every cell. Why: the target's bowl read straight
    behind each grid point is noisy (lumps, the rolled inner rim): sampled as is, the ear's back went wavy and
    read as a fold; degree 2 across is the bowl, 3 up lets it open toward the tip."""
    rows, cols = values.shape
    t, u = np.meshgrid(np.linspace(0, 1, rows), np.linspace(-1, 1, cols), indexing="ij")
    basis = np.stack([u ** i * t ** j for i in range(deg_u + 1) for j in range(deg_t + 1)], -1)
    coef = np.linalg.lstsq(basis[valid], values[valid], rcond=None)[0]
    return basis @ coef


def smooth_grid(values, rounds, keep=0.5):
    """(rows, cols, ...) values each blended `1 - keep` toward its 4 neighbours' mean, `rounds` times."""
    v = np.asarray(values, float)
    for _ in range(rounds):
        p = np.pad(v, [(1, 1), (1, 1)] + [(0, 0)] * (v.ndim - 2), mode="edge")
        v = keep * v + (1 - keep) * 0.25 * (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:])
    return v


def fill_grid(values, valid, rounds=200):
    """`values` (rows, cols) with the invalid cells replaced by the mean of their 4 neighbours, round after
    round (a Laplace fill: smooth, never past the valid values' range); the valid cells stay."""
    v = np.where(valid, values, np.nanmean(np.where(valid, values, np.nan)))
    for _ in range(rounds):
        p = np.pad(v, 1, mode="edge")
        mean = 0.25 * (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:])
        v = np.where(valid, values, mean)
    return v


def sheet_normals(front, toward):
    """(rows, cols, 3) unit normals of a grid of points taken as one sheet (central differences along both grid
    directions), each turned to face `toward`. Why the sheet's and not the target's own normals: at an ear's rim
    the surface faces sideways, and a back laid along it widened the ear instead of thickening it."""
    du, dv = np.gradient(front, axis=1), np.gradient(front, axis=0)
    n = np.cross(du, dv)
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12)
    return n * np.where(n @ np.asarray(toward, float) < 0, -1.0, 1.0)[..., None]


def harmonic_fill(points, edges, free, rounds=2000):
    """`points` with every `free` vertex moved, round after round, to the mean of its edge neighbours, the others
    held: a membrane stretched over the held rim (edges (E, 2)). Used to lay a smooth skull under an ear: the
    ear's two sides, both free, close onto one sheet spanning its root."""
    p, free = np.array(points, float), np.asarray(free, bool)
    e = np.asarray(edges)
    a, b = e[free[e].any(1)].T                    # only the edges at a free vertex matter (all of its edges)
    n = len(p)
    count = np.bincount(np.r_[a, b], minlength=n).astype(float)
    move = free & (count > 0)
    rim = np.unique(np.r_[a, b][~free[np.r_[a, b]]])
    if len(rim):
        p[move] = p[rim].mean(0)                  # start flat at the rim's middle: a tall ear converges slowly
    for _ in range(rounds):
        acc = np.stack([np.bincount(a, p[b, k], n) + np.bincount(b, p[a, k], n) for k in range(3)], 1)
        p[move] = acc[move] / count[move, None]
    return p


def near_weight(d, near, far):
    """1 at distance <= near, 0 at >= far, smoothstep between (the share of the ear-side fit a head vertex takes)."""
    w = np.clip((np.asarray(d, float) - near) / (far - near), 0, 1)
    return 1 - w * w * (3 - 2 * w)


def ear_least(above, root_least, flap_least, zone, ease=0.25):
    """Thickness each ear point must keep: the root's up to `zone` of the height above the root line (and all
    of the sunk part), eased over `ease` to the flap's."""
    share = np.clip((np.asarray(above) - zone) / ease, 0, 1)
    return root_least + share * (flap_least - root_least)


def ear_cup(above, u, half, cup):
    """(rows, cols) mm each ear front point goes BACK (+Y) to make the conch: `cup` = (depth as a share of the
    row's half width `half` (rows,), height share where it is full from, to). Deepest in the middle column
    (1 - u^2, 0 at both rims), eased in from the root line (0 there: the root lies on the skull) and out to the
    closed tip (0 there: the pinched top would fold)."""
    depth, rise, fall = cup
    t = np.asarray(above, float)
    t = t[:, None] if t.ndim == 1 else t          # one height per row, or per point (bat_ear_grid's `above`)
    ease = lambda x: (lambda c: c * c * (3 - 2 * c))(np.clip(x, 0, 1))
    along = ease(t / rise) * (1 - ease((t - fall) / (1 - fall)))
    return depth * np.asarray(half, float)[:, None] * along * (1 - np.asarray(u, float) ** 2)[None, :]


def ear_shell(front, back):
    """Ear piece points in ear_grid's order from each cell's front (the bowl, toward the viewer) and back point
    (rows, cols, 3): ring r = front 0..cols-1, then back cols-1..0."""
    return np.concatenate([front, back[:, ::-1]], 1).reshape(-1, 3)


def mirror_similarity(src, dst):
    """(scale, turn (3, 3), move (3,)) with dst ~ scale * turn @ src + move in least squares, the turn a pitch
    about X only and the move in Y, Z only: both heads stay mirrored about x = 0 (a free Umeyama on sampled
    pairs rolls or yaws a little, and symmetrize then pinches the head). Pairs are given; the caller pairs
    both ways (nearest from src and from dst), since one-way nearest pairs shrink a free scale."""
    src, dst = np.asarray(src, float), np.asarray(dst, float)
    a, b = src[:, 1:] - src[:, 1:].mean(0), dst[:, 1:] - dst[:, 1:].mean(0)
    angle = np.arctan2((a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum(), (a * b).sum())
    c, s_ = np.cos(angle), np.sin(angle)
    r2 = np.array([[c, -s_], [s_, c]])
    turned = a @ r2.T
    scale = ((turned * b).sum() + src[:, 0] @ dst[:, 0]) / ((a * a).sum() + src[:, 0] @ src[:, 0])
    turn = np.eye(3)
    turn[1:, 1:] = r2
    move = np.zeros(3)
    move[1:] = dst[:, 1:].mean(0) - scale * r2 @ src[:, 1:].mean(0)
    return float(scale), turn, move


def neck_ease(points, ring, gap, c, n, reach, k=4):
    """(len(points), 3) moves for head points near a neck ring: each ring point's `gap` (ring point minus the
    head's own surface there) spread to the points round the neck at its angle (inverse-square mean over the k
    nearest ring points, compared across the neck: the along-neck part dropped), times a weight 1 at the ring's
    plane (centre c, unit normal n toward the head), 0 at `reach` ahead and beyond (smoothstep). Behind the
    plane: no move. Why: when the head and the body come from two runs the head's neck is narrower than the
    body's ring, and welded as is the seam stood round the throat as a collar; a membrane over the zone instead
    flattened the back of the skull."""
    p, ring, gap, c, n = (np.asarray(a, float) for a in (points, ring, gap, c, n))
    flat = lambda q: q - np.outer((q - c) @ n, n)
    d = np.linalg.norm(flat(p)[:, None] - flat(ring)[None], axis=2)
    near = np.argsort(d, axis=1)[:, :k]
    w = 1.0 / np.maximum(np.take_along_axis(d, near, 1), 1e-9) ** 2
    spread = (w[:, :, None] * gap[near]).sum(1) / w.sum(1)[:, None]
    ahead = (p - c) @ n
    return spread * (near_weight(ahead, 0.0, reach) * (ahead >= 0))[:, None]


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
    # a bat ear's grid: on the slanted root line at the bottom, an arch at the top, rims on the outline
    hts = np.linspace(0, 1, 11)
    grid, above = bat_ear_grid(6, 5, hts, np.zeros(11), 0.4 * (1 - hts), (-0.4, 0.25), (0.4, -0.25), 0.95, 0.1)
    assert np.allclose(grid[0, [0, -1]], ((-0.4, 0.25), (0.4, -0.25))) and np.allclose(grid[-1, :, 1], 0.95 - 0.1 * np.linspace(-1, 1, 5) ** 2)
    assert np.allclose(grid[2, -1, 0], 0.4 * (1 - grid[2, -1, 1])) and np.allclose(above[:, 0], np.linspace(0, 1, 6))
    assert np.all(np.diff(grid[..., 0], axis=1) > 0) and np.all(np.diff(grid[..., 1], axis=0) > 0)   # never folds
    scale, shift = fit_scale_shift([(0, 0), (0, 1)], [(10, 5), (10, 7)])
    assert abs(scale - 2) < 1e-9 and np.allclose(shift, (10, 5)) and np.allclose(turn_2d((1, 0), np.pi / 2), (0, 1))
    vals, ok = np.arange(12.0).reshape(3, 4), np.ones((3, 4), bool)
    ok[1, 1:3] = False
    filled = fill_grid(np.where(ok, vals, 0), ok)
    assert np.allclose(filled[ok], vals[ok]) and np.allclose(filled[1, 1:3], (5, 6), atol=0.6)
    assert np.allclose(smooth_grid(np.ones((3, 3, 2)), 3), 1) and np.allclose(ear_least([-0.2, 0.3, 0.9], 4, 2.5, 0.45), (4, 4, 2.5))
    xs, zs = np.meshgrid(np.linspace(0, 4, 5), np.linspace(0, 3, 4))
    bowl = np.stack([xs, -0.1 * (xs - 2) ** 2, zs], -1)             # a sheet in x-z, its middle set back (a bowl)
    n = sheet_normals(bowl, (0, -1, 0))
    assert np.allclose(np.linalg.norm(n, axis=-1), 1) and (n[..., 1] < 0).all() and n[0, 0, 0] > 0 > n[0, -1, 0]
    line = np.array([[0, 0, 0], [1, 5, 0], [2, -3, 0], [3, 0, 0]], float)   # a path: its middle pulled straight
    flat = harmonic_fill(line, [(0, 1), (1, 2), (2, 3)], [False, True, True, False], 500)
    assert np.allclose(flat, [[0, 0, 0], [1, 0, 0], [2, 0, 0], [3, 0, 0]], atol=1e-6)
    tt, uu = np.meshgrid(np.linspace(0, 1, 6), np.linspace(-1, 1, 5), indexing="ij")
    smooth = 2 + uu ** 2 - tt ** 3
    noisy, ok = smooth + 0.01 * np.sin(7 * tt + 5 * uu), np.ones(smooth.shape, bool)
    ok[0, 0] = ok[5, 4] = False
    assert np.abs(fit_grid(noisy, ok) - smooth).max() < 0.02
    assert np.allclose(near_weight([5, 20, 25, 40], 10, 30), [1, 0.5, 0.15625, 0])
    shell = ear_shell(np.zeros((2, 3, 3)), np.ones((2, 3, 3)))
    assert shell.shape == (12, 3) and np.allclose(shell[:3], 0) and np.allclose(shell[3:6], 1)
    cup = ear_cup(np.linspace(0, 1, 6), np.linspace(-1, 1, 5), np.full(6, 10.0), (0.5, 0.3, 0.8))
    assert np.allclose(cup[[0, -1]], 0) and np.allclose(cup[:, [0, -1]], 0) and cup[3, 2] == cup.max() == 5.0
    g = ear_grid(5, 4)
    assert len(g) == 4 * 8 + 2 * 3 and open_edges(g) == 0 and inverted_edges(g) == 0
    s = symmetrize(p * (1.01, 1, 1) + (0.001, 0, 0), m)
    assert np.allclose(s[m] * (-1, 1, 1), s)
    # a drop ear: a blob standing 10 mm off a flat skull, its lower half hanging free over the cheek
    zz, yy = np.mgrid[0:60, 0:50]
    blob = ((yy - 25) / 12.0) ** 2 + ((zz - 30) / 20.0) ** 2 < 1
    outer = 50.0 + 10.0 * blob
    free = blob & (zz < 30)
    mask, skull = drop_ear_mask(outer, np.full(outer.shape, 50.0), np.ones(outer.shape, bool), free, grow=25)
    assert (mask == blob).mean() > 0.98 and np.abs(skull[~blob] - 50).max() < 1e-6
    lips = outer.copy()
    lips[50:55, 2:8] += 10                                          # a second, smaller free flap (the flews)
    m2, _ = drop_ear_mask(lips, np.full(outer.shape, 50.0), np.ones(outer.shape, bool), free | (lips > 55) & (zz > 49), grow=25)
    assert not m2[50:55, 2:8].any() and m2.sum() > 0.9 * blob.sum()
    tip, front, back = drop_ear_frame(blob[::-1])                   # rows up: the blob's bottom is the tip
    assert front[0] < back[0] and tip[1] < min(front[1], back[1]) and abs(tip[0] - 25.5) < 3
    ring = np.array([[np.cos(a), np.sin(a), 0.0] for a in np.linspace(0, 2 * np.pi, 12, endpoint=False)]) * 10
    tube = ring * 0.8 + (0, 0, 3)                                     # a narrower neck 3 ahead of the ring
    mv = neck_ease(np.vstack([tube, tube + (0, 0, 20), tube - (0, 0, 6)]), ring, ring * 0.2, (0, 0, 0), (0, 0, 1), 10, k=1)
    assert np.allclose(mv[:12], ring * 0.2 * near_weight(3, 0, 10)) and np.allclose(mv[12:], 0)
    rng = np.random.default_rng(1)
    head = rng.normal(size=(200, 3)) * (30, 50, 40)
    head = np.vstack([head, head * (-1, 1, 1)])                    # a mirrored cloud
    pitch = np.array([[1, 0, 0], [0, np.cos(0.2), -np.sin(0.2)], [0, np.sin(0.2), np.cos(0.2)]])
    sc, tn, mv = mirror_similarity(head, 1.08 * head @ pitch.T + (0, -12, 30))
    assert abs(sc - 1.08) < 1e-9 and np.allclose(tn, pitch) and np.allclose(mv, (0, -12, 30))
    print("retopo_v2 selftest ok")


if __name__ == "__main__":
    selftest()
