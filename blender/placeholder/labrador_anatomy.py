"""
LABRADOR ANATOMY - the measurements and pure geometry of the draft Labrador. numpy only, no bpy:
make_placeholder_labrador.py turns what this returns into a Blender mesh and rig.

Frame, as the K9 panel: metres, Z up, nose to -Y, left = +X, paws on Z = 0. Every table gives
the LEFT side or the centre line; the right side is mirrored, never typed.

How the dog is made (three steps, the Blender file does the remeshing between them):
  1. base_parts()   - lofts through measured cross-sections: the centre body in vertical slices
                      from buttock to nose, each leg in horizontal slices from back to paw, the tail.
  2. carve_base()   - the eye sockets, cut into the smoothed base; then
     detail_parts() - the small closed forms added on top: ears, eyeballs, nose pad, toes, pads, dewclaws.
  3. sculpt(co, normals) - brush-like pushes and creases at named landmarks (stop, brows, cheeks,
                      flews, lip line, nostrils, muscles). Moves vertices only, so the solid stays closed.
A dog owner judges this by its silhouette, so the tables below ARE the dog: change a number, look
at the renders. Sizes are an adult male at 0.57 m withers (breed standard 56-57 cm).

Known rough edges (a draft, not the owner's sculpt), so nobody takes them for decisions:
  - eyes are a ball in a cut socket whose rim stands in for the lids: no tear duct, no haw;
  - the coat is one smooth skin: muscles and bone points are low hints, no ribs, no throat folds;
  - legs below the elbow and hock are plain columns; toes are arched lumps, pads only show from below;
  - the ear is a flap fused to the skull and cheek, with no inner ear or fold of the leather;
  - nostrils and the lip line are shallow cuts (a few remesh cells wide), chattery up close;
  - the mouth is closed and solid: an opened jaw stretches the lip line, it does not show a mouth.
"""

import numpy as np

RING = 56            # points round a body section


# ----------------------------------------------------------------------------------------
# Loft tools. A part is (verts (n, 3), faces [[i, j, k, l] or [i, j, k]]), closed.
# ----------------------------------------------------------------------------------------
def dense_rows(keys, step, sigma):
    """Key rows (station, values...) -> one row every `step`, linear then Gaussian-smoothed.
    Trap: sigma rounds every corner by about its own size; a form shorter than 2 sigma (the stop)
    must be typed sharper than it should look."""
    keys = np.array(keys, dtype=float)
    keys = keys[np.argsort(keys[:, 0])]
    s = np.arange(keys[0, 0], keys[-1, 0] + step / 2, step)
    k = max(1, int(3 * sigma / step))
    kernel = np.exp(-0.5 * (np.arange(-k, k + 1) * step / sigma) ** 2)
    kernel /= kernel.sum()
    cols = [np.convolve(np.pad(np.interp(s, keys[:, 0], keys[:, i]), k, mode="edge"), kernel, mode="valid")
            for i in range(1, keys.shape[1])]
    return np.column_stack([s] + cols)


def unit_ring(n_top, n_bottom, count=RING):
    """Superellipse, radius 1: exponent 2 is an ellipse, more is boxier, less is pointier.
    The top half and the bottom half each take their own exponent (a back is not a belly)."""
    t = np.linspace(0, 2 * np.pi, count, endpoint=False)
    c, s = np.cos(t), np.sin(t)
    e = 2.0 / np.where(s >= 0, n_top, n_bottom)
    return np.sign(c) * np.abs(c) ** e, np.sign(s) * np.abs(s) ** e


def loft(rings):
    """Closed tube through equal-sized rings, a fan cap on each end."""
    n = len(rings[0])
    verts = np.concatenate(list(rings) + [[rings[0].mean(axis=0)], [rings[-1].mean(axis=0)]])
    faces = [[r * n + i, r * n + (i + 1) % n, (r + 1) * n + (i + 1) % n, (r + 1) * n + i]
             for r in range(len(rings) - 1) for i in range(n)]
    first, last, end = len(rings) * n, len(rings) * n + 1, (len(rings) - 1) * n
    faces += [[first, (i + 1) % n, i] for i in range(n)]
    faces += [[last, end + i, end + (i + 1) % n] for i in range(n)]
    return verts, faces


def tube(path, ra, rb, wide=None, n=2.0, count=24):
    """Round-ended tube along a polyline. ra is the radius along `wide` (default: sideways),
    rb the radius across it. Used for the tail, the toes and, flattened, the ears."""
    rows = dense_rows(np.column_stack([arc_length(path), path, ra, rb]), 0.004, 0.006)
    p, ra, rb = rows[:, 1:4], rows[:, 4], rows[:, 5]
    tangent = np.gradient(p, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    side = np.cross([0, 0, 1], tangent) if wide is None else np.tile(np.array(wide, float), (len(p), 1))
    side -= tangent * (side * tangent).sum(axis=1, keepdims=True)
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    up = np.cross(tangent, side)
    cx, cz = unit_ring(n, n, count)
    ring = lambda q, a, b, i: q + a * cx[:, None] * side[i] + b * cz[:, None] * up[i]
    cap = np.sin(np.linspace(0, np.pi / 2, 6))[1:-1]          # hemisphere ends, so no flat stump
    rings = [ring(p[0] - tangent[0] * rb[0] * np.sqrt(1 - k * k), ra[0] * k, rb[0] * k, 0) for k in cap]
    rings += [ring(p[i], ra[i], rb[i], i) for i in range(len(p))]
    rings += [ring(p[-1] + tangent[-1] * rb[-1] * np.sqrt(1 - k * k), ra[-1] * k, rb[-1] * k, -1) for k in cap[::-1]]
    return loft(rings)


def arc_length(path):
    path = np.array(path, dtype=float)
    return np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])


def ellipsoid(centre, radii, count=24):
    t = np.linspace(-1, 1, 15)[1:-1]
    cx, cz = unit_ring(2, 2, count)
    c, r = np.array(centre, float), np.array(radii, float)
    return loft([c + np.column_stack([r[0] * np.sqrt(1 - k * k) * cx, np.full(count, r[1] * k), r[2] * np.sqrt(1 - k * k) * cz])
                 for k in t])


def withers_height(co):
    """Top of the body over the shoulder blades, behind where the neck starts to rise."""
    return float(co[np.abs(co[:, 1] + 0.185) < 0.012][:, 2].max())


def mirror(part):
    verts, faces = part
    return verts * [-1, 1, 1], [face[::-1] for face in faces]


# ----------------------------------------------------------------------------------------
# 1. The base: measured sections.
# ----------------------------------------------------------------------------------------
# Centre body, vertical slices from the buttocks (+Y) to the nose (-Y):
#   y, top z, bottom z, half width, height of the widest point (0 bottom .. 1 top), top n, bottom n
BODY = [
    (0.338, 0.480, 0.400, 0.030, 0.50, 2.0, 2.0),    # point of buttock
    (0.325, 0.512, 0.365, 0.084, 0.55, 2.3, 2.0),
    (0.295, 0.534, 0.338, 0.104, 0.60, 2.6, 2.0),    # croup, tail set: broad
    (0.240, 0.547, 0.312, 0.114, 0.60, 2.6, 2.0),    # hips
    (0.170, 0.552, 0.300, 0.103, 0.60, 2.4, 2.1),    # loin: short and wide, a moderate tuck
    (0.100, 0.553, 0.288, 0.109, 0.58, 2.4, 2.1),
    (0.020, 0.553, 0.272, 0.124, 0.55, 2.3, 2.1),    # last ribs
    (-0.060, 0.555, 0.260, 0.132, 0.52, 2.3, 2.2),   # widest of the barrel
    (-0.140, 0.560, 0.255, 0.130, 0.50, 2.2, 2.3),   # deepest chest: the brisket reaches below the elbow
    (-0.200, 0.570, 0.258, 0.120, 0.50, 2.1, 2.4),   # withers; the chest is a broad U between the legs
    (-0.250, 0.606, 0.280, 0.114, 0.52, 2.0, 2.3),   # neck sets in, broad
    (-0.285, 0.652, 0.318, 0.107, 0.52, 2.0, 2.1),   # forechest, prosternum
    (-0.305, 0.680, 0.362, 0.099, 0.50, 2.0, 2.0),   # neck: short, thick, a little arched
    (-0.325, 0.704, 0.418, 0.092, 0.50, 2.0, 2.0),
    (-0.342, 0.720, 0.485, 0.086, 0.50, 2.4, 2.0),   # occiput above, throat below
    (-0.365, 0.727, 0.535, 0.082, 0.48, 2.8, 2.1),   # back skull: broad and flat between the ears
    (-0.405, 0.728, 0.560, 0.082, 0.46, 2.8, 2.1),   # broadest at the cheek bones
    (-0.440, 0.725, 0.574, 0.076, 0.44, 2.7, 2.2),   # brow
    (-0.455, 0.694, 0.580, 0.060, 0.42, 2.6, 2.5),   # stop (typed sharp: the smoothing rounds it)
    (-0.472, 0.688, 0.584, 0.053, 0.45, 3.0, 2.6),   # muzzle root: deep, square
    (-0.505, 0.685, 0.586, 0.051, 0.46, 3.2, 2.7),
    (-0.540, 0.682, 0.589, 0.049, 0.48, 3.2, 2.7),   # hardly tapers: an adult's muzzle is a box
    (-0.564, 0.678, 0.593, 0.046, 0.50, 3.0, 2.6),   # lips under the nose
    (-0.576, 0.668, 0.602, 0.030, 0.50, 2.2, 2.2),
]
# Legs, horizontal slices from inside the body down to the paw (left side):
#   z, front y, back y, inner x, outer x
FRONT_LEG = [
    (0.535, -0.215, -0.165, 0.022, 0.080),   # top of the shoulder blade, under the withers
    (0.470, -0.260, -0.132, 0.032, 0.114),
    (0.410, -0.290, -0.120, 0.038, 0.126),   # point of shoulder
    (0.360, -0.282, -0.116, 0.044, 0.128),   # upper arm and triceps
    (0.310, -0.262, -0.130, 0.050, 0.127),   # elbow, its point at the back
    (0.275, -0.250, -0.156, 0.056, 0.125),
    (0.200, -0.245, -0.174, 0.058, 0.123),   # forearm: strong bone
    (0.135, -0.243, -0.180, 0.061, 0.121),
    (0.108, -0.247, -0.176, 0.059, 0.123),   # carpus (wrist)
    (0.070, -0.256, -0.193, 0.061, 0.121),   # pastern, sloping a little
    (0.040, -0.266, -0.204, 0.059, 0.123),
    (0.012, -0.272, -0.208, 0.057, 0.125),
]
HIND_LEG = [
    (0.520, 0.200, 0.290, 0.020, 0.092),     # rump
    (0.460, 0.150, 0.336, 0.024, 0.126),     # hip, point of buttock behind
    (0.400, 0.120, 0.340, 0.022, 0.133),     # thigh at its broadest: wide from behind too
    (0.345, 0.106, 0.332, 0.032, 0.134),
    (0.295, 0.090, 0.318, 0.046, 0.130),     # stifle (knee) in front, well bent
    (0.255, 0.140, 0.300, 0.052, 0.126),     # gaskin (second thigh), muscled, sloping back
    (0.215, 0.196, 0.316, 0.055, 0.123),
    (0.170, 0.246, 0.342, 0.058, 0.119),     # Achilles tendon runs to the hock
    (0.130, 0.270, 0.366, 0.058, 0.119),     # hock, let down low, its point at the back
    (0.100, 0.282, 0.346, 0.060, 0.117),
    (0.060, 0.284, 0.338, 0.060, 0.116),     # rear pastern, short and upright
    (0.040, 0.276, 0.336, 0.057, 0.119),
    (0.012, 0.266, 0.332, 0.055, 0.121),
]
# Otter tail: thick at the root, tapering, carried just below the top line.  (x, y, z), radius
TAIL = [((0, 0.300, 0.492), 0.047), ((0, 0.350, 0.492), 0.043), ((0, 0.410, 0.488), 0.036),
        ((0, 0.470, 0.480), 0.029), ((0, 0.525, 0.468), 0.020), ((0, 0.572, 0.456), 0.010)]

EYE = (0.041, -0.452, 0.697)    # where the eye opens on the skin; the builder snaps it to the real surface
EYE_AXIS = (0.72, 0.62, 0.30)   # inner corner to outer corner: out, back and a little up
EYE_OPEN = (0.0140, 0.0074)     # half length and half height of the almond between the lids
EYE_PIT = 0.0055                # how deep the socket is cut; its rim is the lids
EYE_R = 0.011                   # eyeball; bigger than the opening is high, so the lids cover its top and bottom
NOSE = (0.0, -0.574, 0.660)
NOSE_R = (0.022, 0.012, 0.016)
# Ear: the middle line of the flap from its root on the skull to its tip, with its half width.
# It lies against the skull and cheek (the remesh fuses the two), only its edges stand proud.
EAR = [((0.060, -0.350, 0.704), 0.020), ((0.072, -0.352, 0.706), 0.031), ((0.083, -0.356, 0.690), 0.037),
       ((0.087, -0.363, 0.660), 0.033), ((0.085, -0.371, 0.628), 0.023), ((0.079, -0.378, 0.600), 0.011)]
# Half thickness along the ear: fleshy at the root so it joins the skull with no gap behind it (a gap
# would be a handle: still watertight, but a hole through the head), thin leather below. Never
# under two remesh cells in all.
EAR_THICK = [0.011, 0.011, 0.007, 0.005, 0.005, 0.005]
# Paws: (centre of the pad mound, toe-tip y for inner and outer pairs)
FRONT_PAW = ((0.091, -0.258, 0.031), -0.308, -0.298)
HIND_PAW = ((0.088, 0.296, 0.030), 0.246, 0.256)


# Short-coupled: the tables above were typed with a loin about 3 cm too long. Everything behind the
# ribs (rows, hind legs, tail, joints, brush landmarks) is slid forward here, in one place, so the
# numbers above still agree with each other. Trap: a new rear landmark must go through couple() too.
COUPLING = 0.030


def couple(y):
    t = np.clip((np.asarray(y, float) + 0.06) / 0.20, 0, 1)
    return y - COUPLING * t * t * (3 - 2 * t)


def coupled(point):
    return (point[0], float(couple(point[1])), point[2])


BODY = [(float(couple(row[0])),) + row[1:] for row in BODY]
HIND_LEG = [(z, float(couple(yf)), float(couple(yb)), xi, xo) for z, yf, yb, xi, xo in HIND_LEG]
TAIL_TYPED = TAIL          # the joints table couples every point itself, so it reads the typed tail
TAIL = [(coupled(p), r) for p, r in TAIL]
HIND_PAW = (coupled(HIND_PAW[0]), float(couple(HIND_PAW[1])), float(couple(HIND_PAW[2])))


def body_part():
    rings = []
    for y, top, bottom, w, wide_at, n_top, n_bottom in dense_rows(BODY, 0.0025, 0.004):
        cx, cz = unit_ring(n_top, n_bottom)
        mid = bottom + (top - bottom) * wide_at
        rings.append(np.column_stack([w * cx, np.full(RING, y), mid + np.where(cz >= 0, top - mid, mid - bottom) * cz]))
    return loft(rings)


def leg_part(rows):
    cx, cy = unit_ring(2.2, 2.2, 40)
    return loft([np.column_stack([(xi + xo) / 2 + (xo - xi) / 2 * cx, (yf + yb) / 2 + (yb - yf) / 2 * cy, np.full(40, z)])
                 for z, yf, yb, xi, xo in dense_rows(rows, 0.004, 0.008)])


def base_parts():
    left = [leg_part(FRONT_LEG), leg_part(HIND_LEG)]
    for (c, _, _), length in ((FRONT_PAW, 0.043), (HIND_PAW, 0.041)):
        left.append(ellipsoid(c, (0.036, length, 0.032)))
    tail = tube([p for p, _ in TAIL], [r for _, r in TAIL], [r for _, r in TAIL])
    return [body_part(), tail] + left + [mirror(p) for p in left]


# ----------------------------------------------------------------------------------------
# 2. The details added to the smoothed base.
# ----------------------------------------------------------------------------------------
def paw_details(paw, heel_y):
    (cx, cy, _), tip_inner, tip_outer = paw
    parts = []
    for dx, tip in ((-0.027, tip_outer), (-0.009, tip_inner), (0.009, tip_inner), (0.027, tip_outer)):
        root = cy + (tip - cy) * 0.10
        knuckle = cy + (tip - cy) * 0.55
        path = [(cx + 0.60 * dx, root, 0.040), (cx + 0.90 * dx, knuckle, 0.047), (cx + dx, tip, 0.013)]   # arched: a cat foot
        parts.append(tube(path, [0.0095, 0.0105, 0.0095], [0.011, 0.012, 0.011], count=16))
    parts.append(ellipsoid((cx, heel_y, 0.014), (0.024, 0.017, 0.014), 16))   # the big pad behind the toes
    return parts


def pit(co, point, out, along, half, depth, flip=(1, 1, 1)):
    """Cut a steep-walled oval pit: `half` = (half length along `along`, half height), `out` the
    surface normal. Unlike push() the wall is steep, so the rim reads as an edge (lids, nostrils)."""
    out, along = np.array(out, float) * flip, np.array(along, float) * flip
    out /= np.linalg.norm(out)
    along -= out * (along @ out)
    along /= np.linalg.norm(along)
    d = co - np.array(point, float) * flip
    r2 = (d @ along / half[0]) ** 2 + (d @ np.cross(out, along) / half[1]) ** 2
    co -= out * (depth * np.clip((1 - r2) * 3, 0, 1) * (np.abs(d @ out) < 0.012))[:, None]


def carve_base(co, normals):
    """Cut the eye sockets into the smoothed base, in place. Returns the left eyeball's centre: the
    ball goes in with the details, set back so only an almond of it shows between the socket's rims."""
    i = np.linalg.norm(co - np.array(EYE), axis=1).argmin()
    point, out = co[i].copy(), normals[i] / np.linalg.norm(normals[i])
    for flip in ((1, 1, 1), (-1, 1, 1)):
        pit(co, point, out, EYE_AXIS, EYE_OPEN, EYE_PIT, flip)
    return point - out * (EYE_R + 0.0015)


def detail_parts(eyeball):
    ear = tube([p for p, _ in EAR], [w for _, w in EAR], EAR_THICK, wide=(0, -1, 0), n=3.0, count=32)
    dewclaw = ellipsoid((FRONT_LEG[8][3] + 0.002, -0.208, 0.088), (0.0065, 0.008, 0.012), 12)   # inside of the front pastern
    carpal_pad = ellipsoid((0.091, -0.181, 0.100), (0.008, 0.0065, 0.009), 12)   # the stopper pad behind the wrist
    left = [ear, ellipsoid(eyeball, (EYE_R,) * 3, 20), dewclaw, carpal_pad]
    left += paw_details(FRONT_PAW, -0.224) + paw_details(HIND_PAW, float(couple(0.324)))
    return [ellipsoid(NOSE, NOSE_R, 20)] + left + [mirror(p) for p in left]


# ----------------------------------------------------------------------------------------
# 3. Sculpt: pushes and creases at landmarks, both sides at once.
# ----------------------------------------------------------------------------------------
def falloff(d):
    return np.clip(1 - d * d, 0, 1) ** 2     # the sculpt brushes' smooth falloff


def both_sides(point):
    return [np.array(point, float)] if abs(point[0]) < 1e-9 else [np.array(point, float), np.array(point, float) * [-1, 1, 1]]


def push(co, centre, radius, move):
    """Grab-brush dab: move everything within `radius` of `centre` by `move`, fading to the edge.
    `move` is typed for the left side; its X flips on the right."""
    for c in both_sides(coupled(centre)):
        flip = [-1, 1, 1] if c[0] < 0 else [1, 1, 1]
        co += falloff(np.linalg.norm(co - c, axis=1) / radius)[:, None] * (np.array(move, float) * flip)


def crease(co, normals, line, width, depth):
    """Draw-brush stroke along a polyline: sink (depth > 0) or raise the surface along its normal."""
    for sign in ((1, -1) if any(abs(p[0]) > 1e-9 for p in line) else (1,)):
        pts = np.array([coupled(p) for p in line], float) * [sign, 1, 1]
        # Snap the typed line onto the skin: a stroke typed a few millimetres off the surface would
        # otherwise fade out and leave a gap (the lip line did).
        pts = np.array([co[np.linalg.norm(co - p, axis=1).argmin()] for p in pts])
        best = np.full(len(co), np.inf)
        for a, b in zip(pts, pts[1:]):
            t = np.clip((co - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
            best = np.minimum(best, np.linalg.norm(co - (a + t[:, None] * (b - a)), axis=1))
        co -= normals * (depth * falloff(best / width))[:, None]


LIP_LINE = [(0.000, -0.584, 0.630), (0.018, -0.582, 0.627), (0.040, -0.568, 0.622), (0.050, -0.545, 0.615),
            (0.054, -0.512, 0.606), (0.056, -0.486, 0.598), (0.058, -0.468, 0.594)]


def lip_z(y):
    """Height of the lip line at a muzzle station: the jaw's skin is below it (used for jaw weights)."""
    pts = np.array(LIP_LINE)
    return np.interp(y, pts[:, 1], pts[:, 2])


def sculpt(co, normals):
    """All brush work, in place. Order matters only where dabs overlap (socket before brow)."""
    # -- head
    push(co, (0.040, -0.444, 0.716), 0.022, (0.002, -0.004, 0.002))   # brow ridge over the eye
    push(co, (0, -0.448, 0.712), 0.018, (0, 0.003, -0.004))     # furrow running up from the stop
    crease(co, normals, [(0, -0.440, 0.728), (0, -0.385, 0.730)], 0.014, 0.002)      # and on over the flat skull
    push(co, (0, -0.340, 0.722), 0.022, (0, 0.003, 0.003))      # occiput
    push(co, (0.078, -0.400, 0.612), 0.040, (0.004, 0, 0))      # cheek (masseter)
    push(co, (0.060, -0.458, 0.648), 0.022, (-0.004, 0, 0))     # hollow under the eye, before the cheek
    push(co, (0.052, -0.490, 0.600), 0.030, (0.003, 0, -0.006)) # flews: the pendulous upper lip, lowest at its corner
    push(co, (0.046, -0.552, 0.640), 0.024, (0.003, -0.001, 0)) # whisker pads
    push(co, (0, -0.540, 0.588), 0.032, (0, 0, 0.005))          # the chin is shallower than the flews
    crease(co, normals, LIP_LINE, 0.0075, 0.004)
    push(co, (0.056, -0.470, 0.594), 0.010, (-0.004, 0.002, 0)) # the corner of the mouth, tucked under the flew
    crease(co, normals, [(0, -0.587, 0.668), (0, -0.587, 0.648), (0, -0.584, 0.630)], 0.0035, 0.002)   # septum groove, then philtrum
    for flip in ((1, 1, 1), (-1, 1, 1)):                        # nostrils: comma-shaped, opening to the side
        pit(co, (0.0095, -0.585, 0.661), (0.25, -1, 0.1), (1, 0.2, -0.35), (0.0065, 0.004), 0.006, flip)
    crease(co, normals, [(0.014, -0.583, 0.658), (0.021, -0.577, 0.655)], 0.003, 0.0025)   # their side slits
    # -- neck and trunk
    push(co, (0, -0.300, 0.400), 0.070, (0, -0.007, 0))         # prosternum, the breast bone's point
    crease(co, normals, [(0.040, -0.290, 0.440), (0.050, -0.270, 0.360)], 0.035, 0.0015)   # groove between it and the shoulder
    push(co, (0.108, 0.105, 0.420), 0.075, (-0.007, 0, 0))      # hollow of the flank
    crease(co, normals, [(0.126, 0.050, 0.320), (0.112, 0.085, 0.470)], 0.040, 0.002)   # where the ribs end and the loin begins
    crease(co, normals, [(0.116, -0.265, 0.455), (0.106, -0.225, 0.530)], 0.030, 0.003)   # front edge of the shoulder blade
    crease(co, normals, [(0.110, -0.200, 0.530), (0.126, -0.250, 0.430)], 0.012, -0.002)  # its spine, a low ridge
    crease(co, normals, [(0.129, -0.118, 0.330), (0.118, -0.125, 0.470)], 0.030, 0.003)   # behind the triceps
    # -- front leg
    push(co, (0.128, -0.215, 0.440), 0.060, (0.004, 0, 0))      # shoulder muscle
    push(co, (0.122, -0.150, 0.385), 0.050, (0.004, 0.004, 0))  # triceps
    push(co, (0.106, -0.144, 0.304), 0.022, (0, 0.010, -0.002)) # point of the elbow, bone under the skin
    push(co, (0.091, -0.180, 0.112), 0.016, (0, 0.004, 0))      # pisiform: the knob behind the carpus
    crease(co, normals, [(0.124, -0.200, 0.250), (0.122, -0.205, 0.150)], 0.012, 0.0015)  # between the forearm muscles
    # -- hind leg
    push(co, (0.134, 0.225, 0.400), 0.070, (0.004, 0, 0))       # thigh muscle
    push(co, (0.092, 0.092, 0.295), 0.030, (0, -0.007, 0))      # stifle
    crease(co, normals, [(0.131, 0.285, 0.300), (0.128, 0.265, 0.460)], 0.030, 0.002)    # between the thigh muscles
    push(co, (0.126, 0.225, 0.240), 0.035, (0.004, 0, 0))       # gaskin muscle
    push(co, (0.122, 0.300, 0.190), 0.024, (-0.004, 0, 0))      # hollow before the Achilles tendon, both sides
    push(co, (0.056, 0.300, 0.190), 0.024, (0.003, 0, 0))
    push(co, (0.088, 0.364, 0.134), 0.020, (0, 0.006, 0))       # point of the hock, bone under the skin
    np.maximum(co[:, 2], 0.0, out=co[:, 2])                     # paws stand flat on the plate


def own_masks(co):
    """{region id: 0/1 per vertex} for the skin that IS the sculpted ear or tail (D-PARTS-1), so a
    swapped ear or tail part can hide it. Geometric, not from bone weights: weights bleed into the
    skull and the croup, and hiding by them would open the head."""
    ear = dense_rows(np.column_stack([arc_length([p for p, _ in EAR]), [p for p, _ in EAR], [w for _, w in EAR]]), 0.004, 0.006)
    masks = {}
    for name, sign in (("ear-own.L", 1), ("ear-own.R", -1)):
        flat = np.linalg.norm(co[:, None, [0, 2]] - ear[None, :, [1, 3]] * [sign, 1], axis=2)   # distance in the X-Z slice
        i = flat.argmin(axis=1)
        masks[name] = ((flat.min(axis=1) < max(EAR_THICK) + 0.003) & (np.abs(co[:, 1] - ear[i, 2]) < ear[i, 4] + 0.004)
                       & (co[:, 0] * sign > EAR[0][0][0] - 0.004)).astype(float)
    tail = dense_rows(np.column_stack([arc_length([p for p, _ in TAIL]), [p for p, _ in TAIL], [r for _, r in TAIL]]), 0.004, 0.006)
    near = np.linalg.norm(co[:, None, :] - tail[None, :, 1:4], axis=2)
    masks["tail-own"] = ((near.min(axis=1) < tail[near.argmin(axis=1), 4] + 0.005) & (co[:, 1] > couple(0.335))).astype(float)
    return masks


# ----------------------------------------------------------------------------------------
# The joints of this anatomy: where each bone of the K9 master rig sits in THIS dog.
#   name: (head, tail). ".L" lines are mirrored to ".R" by the builder, like the panel's table.
# ----------------------------------------------------------------------------------------
_tail = np.array([p for p, _ in TAIL_TYPED])
_tail_at = lambda f: tuple(np.array([np.interp(f, np.linspace(0, 1, len(_tail)), _tail[:, i]) for i in range(3)]).round(4))
JOINTS = {
    "root": ((0, 0, 0), (0, -0.10, 0)),
    "pelvis": ((0, 0.200, 0.500), _tail_at(0)),
    "spine.01": ((0, 0.200, 0.500), (0, 0.080, 0.503)),
    "spine.02": ((0, 0.080, 0.503), (0, -0.040, 0.503)),
    "spine.03": ((0, -0.040, 0.503), (0, -0.140, 0.508)),
    "spine.04": ((0, -0.140, 0.508), (0, -0.215, 0.520)),
    "neck.01": ((0, -0.215, 0.520), (0, -0.272, 0.578)),
    "neck.02": ((0, -0.272, 0.578), (0, -0.325, 0.632)),
    "head": ((0, -0.325, 0.632), (0, -0.440, 0.652)),
    "snout": ((0, -0.458, 0.640), (0, -0.575, 0.636)),
    "jaw": ((0, -0.385, 0.612), (0, -0.565, 0.598)),            # hinge under and behind the eye
    "tongue.01": ((0, -0.410, 0.604), (0, -0.445, 0.604)),
    "tongue.02": ((0, -0.445, 0.604), (0, -0.480, 0.604)),
    "tongue.03": ((0, -0.480, 0.604), (0, -0.515, 0.604)),
    "tongue.04": ((0, -0.515, 0.604), (0, -0.548, 0.604)),
    **{f"tail.0{i + 1}": (_tail_at(i / 5), _tail_at((i + 1) / 5)) for i in range(5)},
    "eye.L": (EYE, (EYE[0], EYE[1] - 0.025, EYE[2])),
    "eyelid.upper.L": ((EYE[0], EYE[1], EYE[2] + 0.011), (EYE[0], EYE[1] - 0.025, EYE[2] + 0.011)),
    "eyelid.lower.L": ((EYE[0], EYE[1], EYE[2] - 0.011), (EYE[0], EYE[1] - 0.025, EYE[2] - 0.011)),
    "ear.01.L": (EAR[0][0], EAR[2][0]),
    "ear.02.L": (EAR[2][0], EAR[4][0]),
    "ear.03.L": (EAR[4][0], EAR[5][0]),
    "scapula.L": ((0.050, -0.185, 0.535), (0.091, -0.272, 0.412)),       # to the point of shoulder
    "upper_arm.L": ((0.091, -0.272, 0.412), (0.091, -0.188, 0.305)),     # to the elbow
    "forearm.L": ((0.091, -0.188, 0.305), (0.091, -0.210, 0.112)),       # to the carpus
    "front_pastern.L": ((0.091, -0.210, 0.112), (0.091, -0.238, 0.042)),
    "front_paw.L": ((0.091, -0.238, 0.042), (0.091, -0.300, 0.012)),
    "thigh.L": ((0.070, 0.235, 0.465), (0.088, 0.130, 0.295)),           # hip to stifle
    "shin.L": ((0.088, 0.130, 0.295), (0.088, 0.325, 0.138)),            # to the hock
    "hind_pastern.L": ((0.088, 0.325, 0.138), (0.088, 0.310, 0.042)),
    "hind_paw.L": ((0.088, 0.310, 0.042), (0.088, 0.250, 0.012)),
}
JOINTS = {name: (coupled(head), coupled(tail)) for name, (head, tail) in JOINTS.items()}


if __name__ == "__main__":   # self-check without Blender: python labrador_anatomy.py
    for verts, faces in base_parts() + detail_parts(EYE):
        edges = {}
        for face in faces:
            for a, b in zip(face, face[1:] + face[:1]):
                edges[(min(a, b), max(a, b))] = edges.get((min(a, b), max(a, b)), 0) + 1
        assert set(edges.values()) == {2}, "a loft is not closed"
        assert np.isfinite(verts).all()
    body = body_part()[0]
    assert abs(withers_height(body) - 0.57) < 0.005, withers_height(body)
    assert abs(lip_z(-0.512) - 0.606) < 1e-6
    masks = own_masks(np.array([EAR[3][0], (-EAR[3][0][0],) + EAR[3][0][1:], TAIL[3][0], (0, 0, 0.4)], float))
    assert [m.tolist() for m in masks.values()] == [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]], masks
    print("labrador_anatomy: ok")
