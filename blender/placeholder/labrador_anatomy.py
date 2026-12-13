"""
LABRADOR ANATOMY - the measurements and pure geometry of the draft Labrador. numpy only, no bpy:
make_placeholder_labrador.py turns what this returns into a Blender mesh and rig.

Frame, as the K9 panel: metres, Z up, nose to -Y, left = +X, paws on Z = 0. Every table gives
the LEFT side or the centre line; the right side is mirrored, never typed.

How the dog is made (three steps, the Blender file does the remeshing between them):
  1. base_parts()   - lofts through measured cross-sections: the centre body in vertical slices
                      from buttock to nose, each leg in horizontal slices from back to paw, the tail.
  2. detail_parts() - the small closed forms added on top: ears, eyeballs, nose pad, toes, heel pads.
  3. sculpt(co, normals) - brush-like pushes and creases at named landmarks (stop, brows, cheeks,
                      flews, lip line, nostrils, muscles). Moves vertices only, so the solid stays closed.
A dog owner judges this by its silhouette, so the tables below ARE the dog: change a number, look
at the renders. Sizes are an adult male at 0.57 m withers (breed standard 56-57 cm).

Known rough edges (a draft, not the owner's sculpt), so nobody takes them for decisions:
  - eyes are a dark almond on a shallow ball: no lids, no tear duct;
  - the coat is one smooth skin: muscles are hints, no ribs, no skin folds at the throat or flank;
  - hindquarters read a little narrow and upright from behind; toes are plain rounded lumps;
  - the ear root is a fused lump on the skull, and the lip line shows some brush chatter up close;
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
    (0.325, 0.512, 0.365, 0.074, 0.55, 2.2, 2.0),
    (0.295, 0.534, 0.338, 0.098, 0.60, 2.6, 2.0),    # croup, tail set
    (0.240, 0.547, 0.312, 0.108, 0.60, 2.6, 2.0),    # hips
    (0.170, 0.552, 0.304, 0.108, 0.60, 2.4, 2.1),    # loin: short and wide, a moderate tuck
    (0.100, 0.553, 0.292, 0.113, 0.58, 2.4, 2.1),
    (0.020, 0.553, 0.278, 0.122, 0.55, 2.3, 2.1),    # last ribs
    (-0.060, 0.555, 0.266, 0.130, 0.52, 2.3, 2.2),   # widest of the barrel
    (-0.140, 0.560, 0.262, 0.128, 0.50, 2.2, 2.3),   # deepest chest, brisket just under the elbow
    (-0.200, 0.570, 0.266, 0.118, 0.50, 2.1, 2.4),   # withers; the chest is a broad U between the legs
    (-0.250, 0.600, 0.288, 0.110, 0.52, 2.0, 2.3),   # neck sets in, broad
    (-0.285, 0.645, 0.322, 0.102, 0.52, 2.0, 2.1),   # forechest, prosternum
    (-0.305, 0.675, 0.365, 0.094, 0.50, 2.0, 2.0),   # neck: short, thick, a little arched
    (-0.325, 0.702, 0.420, 0.088, 0.50, 2.0, 2.0),
    (-0.342, 0.718, 0.485, 0.082, 0.50, 2.2, 2.0),   # occiput above, throat below
    (-0.365, 0.729, 0.535, 0.079, 0.48, 2.3, 2.1),   # back skull, broad
    (-0.405, 0.731, 0.556, 0.079, 0.46, 2.3, 2.1),   # broadest at the cheek bones
    (-0.440, 0.727, 0.568, 0.074, 0.44, 2.4, 2.2),   # brow
    (-0.453, 0.686, 0.575, 0.058, 0.40, 2.5, 2.5),   # stop (typed sharp: the smoothing rounds it)
    (-0.470, 0.682, 0.578, 0.051, 0.42, 2.9, 2.5),   # muzzle root: deep, square
    (-0.500, 0.678, 0.580, 0.049, 0.44, 3.0, 2.5),
    (-0.532, 0.673, 0.583, 0.046, 0.45, 3.0, 2.5),
    (-0.552, 0.668, 0.588, 0.042, 0.48, 2.7, 2.4),   # lips under the nose
    (-0.564, 0.656, 0.600, 0.022, 0.50, 2.0, 2.0),
]
# Legs, horizontal slices from inside the body down to the paw (left side):
#   z, front y, back y, inner x, outer x
FRONT_LEG = [
    (0.535, -0.215, -0.165, 0.022, 0.080),   # top of the shoulder blade, under the withers
    (0.470, -0.260, -0.132, 0.032, 0.114),
    (0.410, -0.290, -0.120, 0.038, 0.126),   # point of shoulder
    (0.360, -0.282, -0.116, 0.044, 0.128),   # upper arm and triceps
    (0.310, -0.262, -0.134, 0.050, 0.127),   # elbow, its point at the back
    (0.275, -0.250, -0.156, 0.056, 0.125),
    (0.200, -0.245, -0.174, 0.058, 0.123),   # forearm: strong bone
    (0.135, -0.243, -0.180, 0.061, 0.121),
    (0.108, -0.247, -0.176, 0.059, 0.123),   # carpus (wrist)
    (0.070, -0.250, -0.187, 0.061, 0.121),   # pastern, sloping a little
    (0.040, -0.257, -0.195, 0.059, 0.123),
    (0.012, -0.264, -0.200, 0.057, 0.125),
]
HIND_LEG = [
    (0.520, 0.200, 0.290, 0.020, 0.084),     # rump
    (0.460, 0.155, 0.334, 0.030, 0.117),     # hip, point of buttock behind
    (0.400, 0.125, 0.337, 0.035, 0.126),     # thigh at its broadest
    (0.345, 0.112, 0.328, 0.042, 0.127),
    (0.300, 0.108, 0.318, 0.048, 0.124),     # stifle (knee) in front
    (0.260, 0.142, 0.304, 0.054, 0.121),     # gaskin (second thigh)
    (0.215, 0.198, 0.322, 0.057, 0.119),
    (0.175, 0.248, 0.345, 0.059, 0.117),     # Achilles tendon runs to the hock
    (0.150, 0.270, 0.356, 0.059, 0.118),     # hock, its point at the back
    (0.120, 0.279, 0.345, 0.060, 0.117),
    (0.070, 0.280, 0.337, 0.060, 0.116),     # rear pastern, upright
    (0.040, 0.275, 0.336, 0.057, 0.119),
    (0.012, 0.266, 0.332, 0.055, 0.121),
]
# Otter tail: thick at the root, tapering, carried just below the top line.  (x, y, z), radius
TAIL = [((0, 0.300, 0.490), 0.044), ((0, 0.370, 0.484), 0.040), ((0, 0.450, 0.466), 0.033),
        ((0, 0.520, 0.440), 0.026), ((0, 0.585, 0.410), 0.018), ((0, 0.625, 0.390), 0.011)]

EYE = (0.040, -0.4485, 0.690)   # centre of the eyeball: inside the head, only a shallow cap shows
EYE_R = 0.0105
NOSE = (0.0, -0.566, 0.654)
NOSE_R = (0.022, 0.015, 0.017)
# Ear: the middle line of the flap from its root on the skull to its tip, with its half width.
# It lies against the skull and cheek (the remesh fuses the two), only its edges stand proud.
EAR = [((0.058, -0.350, 0.704), 0.022), ((0.070, -0.352, 0.707), 0.032), ((0.082, -0.356, 0.690), 0.038),
       ((0.088, -0.363, 0.660), 0.035), ((0.087, -0.371, 0.628), 0.026), ((0.081, -0.378, 0.602), 0.013)]
# Half thickness along the ear: fleshy at the root so it joins the skull with no gap behind it (a gap
# would be a handle: still watertight, but a hole through the head). Never under two remesh cells.
EAR_THICK = [0.014, 0.014, 0.012, 0.008, 0.008, 0.008]
# Paws: (centre of the pad mound, toe-tip y for inner and outer pairs)
FRONT_PAW = ((0.091, -0.248, 0.031), -0.298, -0.288)
HIND_PAW = ((0.088, 0.296, 0.030), 0.246, 0.256)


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
        knuckle = cy + (tip - cy) * 0.15
        path = [(cx + 0.55 * dx, knuckle, 0.040), (cx + 0.85 * dx, (knuckle + tip) / 2, 0.041), (cx + dx, tip, 0.015)]
        parts.append(tube(path, [0.0115, 0.0125, 0.0115], [0.012, 0.0135, 0.012], count=16))
    parts.append(ellipsoid((cx, heel_y, 0.014), (0.024, 0.017, 0.014), 16))   # the big pad behind the toes
    return parts


def detail_parts():
    ear = tube([p for p, _ in EAR], [w for _, w in EAR], EAR_THICK, wide=(0, -1, 0), n=3.0, count=32)
    left = [ear, ellipsoid(EYE, (EYE_R,) * 3, 16)]
    left += paw_details(FRONT_PAW, -0.214) + paw_details(HIND_PAW, 0.324)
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
    for c in both_sides(centre):
        flip = [-1, 1, 1] if c[0] < 0 else [1, 1, 1]
        co += falloff(np.linalg.norm(co - c, axis=1) / radius)[:, None] * (np.array(move, float) * flip)


def crease(co, normals, line, width, depth):
    """Draw-brush stroke along a polyline: sink (depth > 0) or raise the surface along its normal."""
    for sign in ((1, -1) if any(abs(p[0]) > 1e-9 for p in line) else (1,)):
        pts = np.array(line, float) * [sign, 1, 1]
        best = np.full(len(co), np.inf)
        for a, b in zip(pts, pts[1:]):
            t = np.clip((co - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
            best = np.minimum(best, np.linalg.norm(co - (a + t[:, None] * (b - a)), axis=1))
        co -= normals * (depth * falloff(best / width))[:, None]


LIP_LINE = [(0.000, -0.572, 0.620), (0.016, -0.569, 0.616), (0.032, -0.556, 0.610), (0.042, -0.535, 0.604),
            (0.048, -0.506, 0.597), (0.051, -0.484, 0.590), (0.053, -0.468, 0.588)]


def lip_z(y):
    """Height of the lip line at a muzzle station: the jaw's skin is below it (used for jaw weights)."""
    pts = np.array(LIP_LINE)
    return np.interp(y, pts[:, 1], pts[:, 2])


def sculpt(co, normals):
    """All brush work, in place. Order matters only where dabs overlap (socket before brow)."""
    # -- head
    push(co, (0.039, -0.450, 0.690), 0.020, (-0.002, 0.003, 0)) # eye socket: the ball sits in, not on
    push(co, (0.036, -0.440, 0.710), 0.022, (0.002, -0.005, 0.002))   # brow ridge over the eye
    push(co, (0, -0.448, 0.712), 0.018, (0, 0.003, -0.004))     # furrow running up from the stop
    push(co, (0.076, -0.398, 0.615), 0.040, (0.004, 0, 0))      # cheek (masseter)
    push(co, (0.058, -0.455, 0.638), 0.022, (-0.004, 0, 0))     # hollow under the eye, before the cheek
    push(co, (0.049, -0.492, 0.598), 0.034, (0.002, 0, -0.004)) # flews: the pendulous upper lip
    push(co, (0.042, -0.545, 0.630), 0.024, (0.003, -0.001, 0)) # whisker pads
    push(co, (0, -0.530, 0.574), 0.032, (0, 0, 0.005))          # the chin is shallower than the flews
    crease(co, normals, LIP_LINE, 0.007, 0.004)
    crease(co, normals, [(0, -0.578, 0.640), (0, -0.572, 0.621)], 0.004, 0.002)       # philtrum
    push(co, (0.0095, -0.580, 0.656), 0.0065, (-0.001, 0.006, 0))                    # nostrils
    crease(co, normals, [(0.013, -0.578, 0.653), (0.021, -0.571, 0.651)], 0.0035, 0.002)   # their side slits
    # -- neck and trunk
    push(co, (0, -0.292, 0.400), 0.060, (0, -0.005, 0))         # prosternum, the breast bone's point
    push(co, (0.100, 0.105, 0.420), 0.075, (-0.007, 0, 0))      # hollow of the flank
    crease(co, normals, [(0.116, -0.265, 0.455), (0.106, -0.225, 0.530)], 0.030, 0.003)   # front edge of the shoulder blade
    crease(co, normals, [(0.127, -0.118, 0.330), (0.116, -0.125, 0.470)], 0.030, 0.003)   # behind the triceps
    # -- front leg
    push(co, (0.126, -0.215, 0.440), 0.060, (0.004, 0, 0))      # shoulder muscle
    push(co, (0.120, -0.150, 0.385), 0.050, (0.003, 0.004, 0))  # triceps
    push(co, (0.106, -0.150, 0.300), 0.022, (0, 0.006, -0.002)) # point of the elbow
    # -- hind leg
    push(co, (0.127, 0.230, 0.400), 0.070, (0.003, 0, 0))       # thigh muscle
    push(co, (0.088, 0.113, 0.298), 0.030, (0, -0.006, 0))      # stifle
    crease(co, normals, [(0.120, 0.275, 0.300), (0.116, 0.250, 0.470)], 0.035, 0.0012)   # between the thigh muscles
    push(co, (0.118, 0.295, 0.215), 0.030, (-0.003, 0, 0))      # hollow before the Achilles tendon
    push(co, (0.060, 0.295, 0.215), 0.030, (0.002, 0, 0))
    push(co, (0.088, 0.353, 0.156), 0.020, (0, 0.004, 0))       # point of the hock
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
    masks["tail-own"] = ((near.min(axis=1) < tail[near.argmin(axis=1), 4] + 0.005) & (co[:, 1] > 0.335)).astype(float)
    return masks


# ----------------------------------------------------------------------------------------
# The joints of this anatomy: where each bone of the K9 master rig sits in THIS dog.
#   name: (head, tail). ".L" lines are mirrored to ".R" by the builder, like the panel's table.
# ----------------------------------------------------------------------------------------
_tail = np.array([p for p, _ in TAIL])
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
    "snout": ((0, -0.456, 0.632), (0, -0.562, 0.626)),
    "jaw": ((0, -0.385, 0.594), (0, -0.555, 0.590)),            # hinge under and behind the eye
    "tongue.01": ((0, -0.410, 0.594), (0, -0.445, 0.594)),
    "tongue.02": ((0, -0.445, 0.594), (0, -0.480, 0.594)),
    "tongue.03": ((0, -0.480, 0.594), (0, -0.515, 0.594)),
    "tongue.04": ((0, -0.515, 0.594), (0, -0.548, 0.594)),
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
    "front_pastern.L": ((0.091, -0.210, 0.112), (0.091, -0.228, 0.042)),
    "front_paw.L": ((0.091, -0.228, 0.042), (0.091, -0.290, 0.012)),
    "thigh.L": ((0.070, 0.235, 0.465), (0.088, 0.145, 0.300)),           # hip to stifle
    "shin.L": ((0.088, 0.145, 0.300), (0.088, 0.322, 0.160)),            # to the hock
    "hind_pastern.L": ((0.088, 0.322, 0.160), (0.088, 0.310, 0.042)),
    "hind_paw.L": ((0.088, 0.310, 0.042), (0.088, 0.250, 0.012)),
}


if __name__ == "__main__":   # self-check without Blender: python labrador_anatomy.py
    for verts, faces in base_parts() + detail_parts():
        edges = {}
        for face in faces:
            for a, b in zip(face, face[1:] + face[:1]):
                edges[(min(a, b), max(a, b))] = edges.get((min(a, b), max(a, b)), 0) + 1
        assert set(edges.values()) == {2}, "a loft is not closed"
        assert np.isfinite(verts).all()
    body = body_part()[0]
    assert abs(withers_height(body) - 0.57) < 0.005, withers_height(body)
    assert abs(lip_z(-0.506) - 0.597) < 1e-6
    masks = own_masks(np.array([EAR[3][0], (-EAR[3][0][0],) + EAR[3][0][1:], TAIL[3][0], (0, 0, 0.4)], float))
    assert [m.tolist() for m in masks.values()] == [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]], masks
    print("labrador_anatomy: ok")
