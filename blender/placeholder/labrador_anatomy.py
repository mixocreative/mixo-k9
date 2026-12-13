"""
LABRADOR ANATOMY - the measurements of the draft Labrador. numpy only, no bpy.
make_labrador_cage.py samples these tables at the cage's own rings; make_placeholder_labrador.py
fits the rig to JOINTS. (The dense lofts and brush work that used to live here went with the
rejected voxel sculpt.)

Frame, as the K9 panel: metres, Z up, nose to -Y, left = +X, paws on Z = 0. Every table gives
the LEFT side or the centre line; the right side is mirrored, never typed.
Sizes are an adult male at 0.57 m withers (breed standard 56-57 cm). A draft: nobody signed these off.
"""

import numpy as np

# ----------------------------------------------------------------------------------------
# Small tools.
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


def arc_length(path):
    path = np.array(path, dtype=float)
    return np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])


def withers_height(co):
    """Top of the body over the shoulder blades: the highest point 30 to 42 % of the dog's length
    back from the nose (-Y). The same rule as reference/clean_reference.py, so a dog fitted to a
    reference measures what the reference was scaled to; it holds for any breed."""
    y = co[:, 1]
    back = (y - y.min()) / (y.max() - y.min())
    return float(co[(back > 0.30) & (back < 0.42)][:, 2].max())


# ----------------------------------------------------------------------------------------
# The measured sections.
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
EAR = [((0.064, -0.353, 0.708), 0.027), ((0.080, -0.354, 0.716), 0.033), ((0.093, -0.358, 0.700), 0.037),
       ((0.098, -0.364, 0.664), 0.036), ((0.097, -0.371, 0.628), 0.027), ((0.092, -0.378, 0.600), 0.012)]
# Half thickness along the ear: fleshy at the root so it joins the skull with no gap behind it (a gap
# would be a handle: still watertight, but a hole through the head), thin leather below. Never
# under two remesh cells in all.
EAR_THICK = [0.009, 0.007, 0.006, 0.0055, 0.005, 0.0045]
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


LIP_LINE = [(0.000, -0.584, 0.630), (0.018, -0.582, 0.627), (0.040, -0.568, 0.622), (0.050, -0.545, 0.615),
            (0.054, -0.512, 0.606), (0.056, -0.486, 0.598), (0.058, -0.468, 0.594)]


def lip_z(y):
    """Height of the lip line at a muzzle station: the jaw's skin is below it (used for jaw weights)."""
    pts = np.array(LIP_LINE)
    return np.interp(y, pts[:, 1], pts[:, 2])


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
    assert abs(lip_z(-0.512) - 0.606) < 1e-6
    masks = own_masks(np.array([EAR[3][0], (-EAR[3][0][0],) + EAR[3][0][1:], TAIL[3][0], (0, 0, 0.4)], float))
    assert [m.tolist() for m in masks.values()] == [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]], masks
    assert all(name[:-2] + ".L" in JOINTS or not name.endswith(".R") for name in JOINTS)
    print("labrador_anatomy: ok")
