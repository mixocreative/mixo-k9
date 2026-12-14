"""FACE V2 - step 1b of the v2 base: eyes, lids, mouth, cavity, nose pad, eyeballs and tongue. numpy only.

Job: cut the face into cage_v2's head and add the two shells. cage_v2.build_cage calls add_face(); every
function here works on its Cage (points + quads) and tags what make_base_v2 later weights by tag.
  - Eye: a 2x3-face hole round the eye, ten-slot rings grown inward on spheres round the eyeball's centre:
    outer lid, a supporting loop, the lid margin (the opening), the inner lid rolling in, the socket wall
    behind the ball, a 3x2 back cap. Slot 0 is the outer corner, then up over the upper lid; slots 0 and 5
    are the corners, 1-4 the upper lid, 6-9 the lower.
  - Eyeball: its own closed quad sphere (24 quads) in the socket; the allowed overlap. Its front is the
    iris group (research/colour-layers-design.md).
  - Mouth: the band of faces under the lip line, mouth corner to mouth corner round the front, is opened;
    the lower lip is drawn to 2.5 mm under and 4 mm inside the upper (SLIGHTLY APART: lips that touch cross
    after subdivision), and three rings grow inward (lip roll, gums and palate / floor, throat), closed by a
    strip at the back. Upper and lower halves are tagged for the jaw.
  - Nose pad and two nostrils on the nose grid (the old master's way).
  - Tongue: its own shell of five 8-vertex rings along tongue.01-.04 on the cavity floor.
Traps:
  - Each lid's rings lie in a PLANE through the eye's corner line (the chord between the two corners, in
    front of the ball's centre), and both lids' bones pivot on that line. A blink turns each plane rigidly
    (weight 1) about it, so the margins meet exactly in one plane and move outward, never into the ball.
    1b first tried lids on spheres pivoting at the ball's centre: the corners then have to lie on the axis,
    90 deg from the gaze, so the margins could only meet with per-slot weights under 1, and linear
    skinning pulls those onto chords that cross (gap 0.9-4.6 mm, hundreds of crossings).
  - The eye's size is in ANGLES on the ball (EYE_THETA), not mm: an opening longer than the ball is wide
    (the old anatomy's 28 mm on an 22 mm ball) has no place on the sphere.
"""
import math

import numpy as np

EYE_R = 11.0                      # mm, the eyeball's radius (anatomy.EYE_R)
EYE_PROUD = 0.0                   # mm the cornea stands out past the skin point (1.0 stood the lids up as a button, quality pass)
EYE_THETA = (math.radians(58), math.radians(34))   # the opening's half size on the ball: along the corners, across (50, 30 read as a slit)
GAZE = np.array((0.25, -0.4, 0.05))  # the left eye looks out and forward; added to the skin's normal (half its weight)
EYE_SLOTS = 10
# (radius over the ball, share of the opening's angle) per ring, outermost first; the socket wall is at an angle.
LID_RINGS = [(2.2, 1.6), (1.4, 1.16), (1.0, 1.0), (0.6, 1.0)]
# The inner lid's plane sits this far INSIDE the margin's (toward the gaze), nearer the ball. Rolled the other
# way (past the margin) the two inner lids passed through each other once the margins met (1b: 1,144).
INNER_TUCK = math.radians(-4)
SOCKET_THETA = math.radians(100)  # the socket wall: just behind the ball's equator
SOCKET_OVER = 3.5                 # mm the wall stands off the ball. 2.5 with the wider opening put the inner lid's subdivided corners 0.3 mm off the turned ball (8 hits, quality pass)
LIP_GAP = (4.0, 2.5)              # mm the lower lip sits inside and under the upper at rest
TONGUE = [(-410, 15, 3.5), (-445, 16, 3.5), (-480, 15, 3.0), (-515, 13, 2.5), (-548, 9, 2.0)]   # y, half width, half thickness
# mm the tongue's middle (and its bones) lie under the lip line. 7 put its middle ON the cavity floor (lip - 7), half
# of it in the jaw, so a little curl took it out through the jaw's skin (quality pass); 5 lays it on the floor.
TONGUE_DROP = 4.0


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def eye_frame(cg, faces, eye_point, axis, side):
    """(centre, n gaze, a toward the outer corner, b up) of one eye, from the skin of the hole's faces."""
    pts = np.array([[cg.at(x) for x in cg.faces[f]] for f in faces])
    normals = np.cross(pts[:, 2] - pts[:, 0], pts[:, 3] - pts[:, 1])
    skin = unit(normals.sum(axis=0))
    skin = skin if skin[0] * side > 0 else -skin                 # out of the head, toward this side
    n = unit(skin + GAZE * [side, 1, 1])
    a = np.asarray(axis, float) * [side, 1, 1]
    a = unit(a - n * (a @ n))
    b = np.cross(n, a)
    b = b if b[2] > 0 else -b
    return np.asarray(eye_point, float) - n * (EYE_R - EYE_PROUD), n, a, b


def lid_ring(frame, rho, scale, extra=0.0):
    """EYE_SLOTS points on the sphere of radius rho round the eye's centre, at `scale` times the opening's
    angle (plus `extra` radians) from the gaze."""
    c, n, a, b = frame
    out = []
    for i in range(EYE_SLOTS):
        phi = 2 * math.pi * i / EYE_SLOTS
        ta, tb = EYE_THETA
        theta = scale * ta * tb / math.hypot(tb * math.cos(phi), ta * math.sin(phi)) + extra
        d = a * math.cos(phi) + b * math.sin(phi)
        out.append(c + rho * (n * math.cos(theta) + d * math.sin(theta)))
    return np.array(out)


def lens_ring(frame, rho, tb, beta=None):
    """EYE_SLOTS points on the sphere of radius rho: the upper ones in the plane through the corner line that
    meets the sphere tb from the gaze straight up, the lower in its mirror. Every ring's corners (slots 0 and
    5) lie ON the corner line, so a lid's turn leaves them where they are whatever their weights: off it, a
    still corner pulled the margin's subdivided points 0.26 mm short of closing (1b)."""
    c, n, a, b = frame
    h = lid_pivot()[0]                                           # the corner line's distance in front of c
    if beta is None:
        beta = math.atan2(rho * math.sin(tb), rho * math.cos(tb) - h)
    reach = math.sqrt(rho ** 2 - h ** 2)
    out = []
    for i in range(EYE_SLOTS):
        phi = 2 * math.pi * i / EYE_SLOTS
        u = n * math.cos(beta) + b * math.sin(beta) * (1 if math.sin(phi) >= 0 else -1)
        s_ = reach * math.cos(phi)
        t = -h * (u @ n) + math.sqrt(max(0.0, (h * (u @ n)) ** 2 - h * h - s_ * s_ + rho * rho))
        out.append(c + n * h + a * s_ + u * t)
    return np.array(out)


def lid_pivot():
    """(mm in front of the ball's centre along the gaze, the margin plane's angle to the gaze in degrees):
    where both lids' bones sit and how far each must turn to bring its margin to the gaze plane."""
    rho, (ta, tb) = EYE_R + LID_RINGS[2][0], EYE_THETA
    return rho * math.cos(ta), math.degrees(math.atan2(math.sin(tb), math.cos(tb) - math.cos(ta)))


def add_eye(cg, faces, frame, side):
    """The eye's rings out of the hole `faces`. Returns {group: verts} for the lids and the socket."""
    c, n, a, b = frame
    ring = cg.open_hole(faces, a, b)
    assert len(ring) == EYE_SLOTS, len(ring)
    rings = []
    margin_beta = math.radians(lid_pivot()[1])
    for k, (over, scale) in enumerate(LID_RINGS):
        beta = margin_beta - INNER_TUCK if k == 3 else None
        ring, _ = cg.grow(ring, lens_ring(frame, EYE_R + over, EYE_THETA[1] * scale, beta), "face")
        rings.append(ring)
    wall, _ = cg.grow(ring, lid_ring(frame, EYE_R + SOCKET_OVER, 0.0, SOCKET_THETA), "face")
    grid, _ = cg.cap_grid(wall, 3, 2, "face", corner=0, bulge=-n * EYE_R * 0.7)
    s = "L" if side > 0 else "R"
    upper, lower = range(1, EYE_SLOTS // 2), range(EYE_SLOTS // 2 + 1, EYE_SLOTS)
    # How much of the lid's turn each ring takes. The outer ring at 0.35 let the supporting loop fold over it
    # at a 76 deg blink (1b: 1,432 crossings); 0.6 still 608; 0.85 none.
    share = (0.85, 1.0, 1.0, 1.0)
    for name, slots in (("upper", upper), ("lower", lower)):
        cg.tag(f"lid.{name}.{s}", [r[i] for r in rings for i in slots], [w for w in share for _ in slots])
        cg.tag(f"lid.margin.{name}.{s}", [rings[2][i] for i in slots])
    for name, slots in (("upper", upper), ("lower", lower)):   # per slot, margin first: the blink solve's unknowns
        cg.lid_slots[f"{name}.{s}"] = [[r[i] for r in (rings[2], rings[1], rings[3], rings[0])] for i in slots]
    cg.tag(f"eye.socket.{s}", wall + [x for row in grid for x in row if x is not None])
    cg.tag(f"eye.lid-faces.{s}", [x for r in rings[:3] for x in r])
    return rings


def add_eyeball(cg, frame, side):
    """A quad sphere (a cube of 2x2 faces a side, pushed onto the ball) with one face looking along the gaze."""
    c, n, a, b = frame
    basis = np.column_stack([a, b, n])
    pts = [np.array(p, float) for p in np.ndindex(3, 3, 3) if p != (1, 1, 1)]
    index = {tuple(p): i for i, p in enumerate(pts)}
    ids = cg.add([c + basis @ (EYE_R * unit(p - 1)) for p in pts])
    for axis in range(3):
        for end in (0, 2):
            for u in range(2):
                for v in range(2):
                    corners = []
                    for du, dv in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        p = [0, 0, 0]
                        p[axis], p[(axis + 1) % 3], p[(axis + 2) % 3] = end, u + du, v + dv
                        corners.append(ids[index[tuple(p)]])
                    cg.quad(*corners, "eyeballs")
    s = "L" if side > 0 else "R"
    cg.tag(f"eyeball.{s}", ids)
    front = [(unit(p - 1) @ (0, 0, 1)) for p in pts]
    cg.tag(f"eyeball.iris.{s}", [x for x, f in zip(ids, front) if f > 0.6], [min(1.0, (f - 0.6) / 0.4) for f in front if f > 0.6])


def mouth_lines(V, grid, first_k, lip_j, n):
    """The upper and lower lip lines, left mouth corner round the front to the right one (17 vertices each)."""
    last = len(V) - 1
    upper = [V[k][lip_j] for k in range(first_k, last + 1)] + [grid[5][c] for c in range(5, 0, -1)] + [V[k][n - lip_j] for k in range(last, first_k - 1, -1)]
    lower = [V[k][lip_j + 1] for k in range(first_k, last + 1)] + [grid[6][c] for c in range(5, 0, -1)] + [V[k][n - lip_j - 1] for k in range(last, first_k - 1, -1)]
    return upper, lower


def add_mouth(cg, V, F, grid, grid_faces, first_k, lip_j, n, lip_z):
    """Open the band under the lip line and grow the cavity. lip_z(y) mm is the lip line's height."""
    upper, lower = mouth_lines(V, grid, first_k, lip_j, n)
    for u, l in zip(upper, lower):                               # lower lip just inside and under the upper
        p = cg.at(u)
        inward = -np.sign(p[0]) * LIP_GAP[0] if abs(p[0]) > 8 else 0.0
        back = LIP_GAP[0] if abs(p[0]) <= 30 and p[1] < -540 else 0.0   # at the front, inside means behind
        cg.co[l] = p + (inward, back, -LIP_GAP[1])
    band = [F[k][lip_j] for k in range(first_k, len(V) - 1)] + list(grid_faces[5]) + [F[k][n - lip_j - 1] for k in range(first_k, len(V) - 1)]
    for f in band:
        cg.faces[f] = None
    ring = upper + lower[::-1]
    corner_y = cg.at(upper[0])[1]
    rings = []
    for t, up, down, narrow in ((0.12, 2.0, -4.0, 0.93), (0.45, 8.0, -5.0, 0.8), (0.85, 9.0, -6.0, 0.6)):
        pts = []
        for i, x in enumerate(ring):
            p = cg.at(x)
            q = np.array((p[0] * 0.45, corner_y + (p[1] - corner_y) * 0.3, lip_z(p[1]) - 1.0))
            r = p + (q - p) * t
            r[0] = p[0] * narrow + (q[0] - p[0] * narrow) * t
            r[2] = lip_z(p[1]) - 1.0 + (up if i < len(upper) else down)
            if t < 0.2:
                r[2] = p[2] + (up if i < len(upper) else down) * 0.5
            pts.append(r)
        ring, _ = cg.grow(ring, pts, "face")
        rings.append(ring)
    lips = upper + lower[::-1]
    cg.carry.update({x: lips[i] for r in rings for i, x in enumerate(r)})     # the short muzzle moves each with its lip
    cg.cap_grid(ring, len(upper) - 1, 1, "face", corner=0, bulge=(0, 3.0, 0))
    half = len(upper)
    # 0 at the mouth corners, full five slots in. Three slots folded the corner of a SHORT muzzle, whose lip
    # stations sit 4 mm apart (1b: 120 crossings with the mouth open).
    slot_w = lambda i: min(1.0, min(i, half - 1 - i) / 5.0)
    cg.tag("mouth.upper", upper + [r[i] for r in rings for i in range(half)], [1.0] * half + [w for w in (0.6, 0.3, 0.1) for _ in range(half)])
    cg.tag("mouth.lower", lower + [r[i] for r in rings for i in range(half, 2 * half)],
           [slot_w(i) for i in range(half)] + [slot_w(2 * half - 1 - i) for r in rings for i in range(half, 2 * half)])
    return upper, lower


def add_nose(cg, grid_faces, nose_mm, pad_r_mm, S):
    """The nose pad (a 14-vertex ring out of 4x3 grid faces, a 4x3 cap) and two nostrils."""
    turn = np.radians([0, 20, 42, 72, 108, 138, 160, 180])
    turn = np.concatenate([turn, 2 * np.pi - turn[-2:0:-1]])
    at = np.asarray(nose_mm, float) + (0, 2, 0)
    pad = lambda rx, rz, y: np.column_stack([rx * S(np.sin(turn), 3), np.full(14, y), at[2] + rz * S(np.cos(turn), 3)])
    ring = cg.open_hole([grid_faces[r][c] for r in (0, 1, 2) for c in (1, 2, 3, 4)], (0, 0, 1), (1, 0, 0))
    cg.place(ring, pad(pad_r_mm[0] + 1.5, pad_r_mm[2] + 0.5, at[1]))
    ring, _ = cg.grow(ring, pad(pad_r_mm[0] + 0.5, pad_r_mm[2] - 0.5, at[1] - 4), "face")
    nose = list(ring)
    g, pad_faces = cg.cap_grid(ring, 4, 3, "face", corner=12, bulge=(0, -4, 0))
    nose += [x for row in g for x in row]
    for side, col in ((1, 3), (-1, 0)):
        f = pad_faces[1][col]
        centre = np.mean([cg.at(x) for x in cg.faces[f]], axis=0)
        ring = cg.open_hole([f], (0, 0, 1), (side, 0, 0))
        rim = np.array([cg.at(x) for x in ring])
        for scale, deep in ((.7, 5.0), (.45, 11.0)):
            ring, _ = cg.grow(ring, centre + (rim - centre) * scale + (0, deep, 0), "face")
            nose += ring
        cg.quad(*ring, "face")
        cg.tag("nostril." + ("L" if side > 0 else "R"), ring)
    cg.tag("nose", nose)


def add_tongue(cg, lip_z, S):
    """Five 8-vertex rings on the cavity floor, root to tip, capped 2x2 at both ends. Returns the rings."""
    phi = np.arange(8) * 2 * np.pi / 8
    rings = []
    for k, (y, w, t) in enumerate(TONGUE):
        z = lip_z(y) - TONGUE_DROP
        pts = np.column_stack([w * S(np.sin(phi), 2.6), np.full(8, y), z + t * S(np.cos(phi), 2.6)])
        if rings:
            ring, _ = cg.grow(rings[-1], pts, "tongue")
        else:
            ring = cg.add(pts)
        rings.append(ring)
        cg.tag(f"tongue.ring.{k}", ring)
    cg.cap_grid(rings[0], 2, 2, "tongue", corner=1, bulge=(0, 4, 0))
    cg.cap_grid(rings[-1], 2, 2, "tongue", corner=1, bulge=(0, -5, 0))
    return rings


# ----------------------------------------------------------------------------------------
# Keys that are the face's own: the flews fit key and the expression keys. Pure functions of the rest points.
# ----------------------------------------------------------------------------------------
EXPRESSIONS = ("brow-raise", "brow-worried", "snarl", "smile", "cheek-puff", "nostril-flare")


def bump(co, centre, sigma):
    """A Gaussian of the distance to `centre`, cut to 0 past three sigma; the left side's centre is mirrored
    to the right for points with x < 0, so every key is exactly symmetric."""
    p = np.column_stack([np.abs(co[:, 0]), co[:, 1], co[:, 2]])
    d = np.linalg.norm(p - np.asarray(centre, float), axis=1)
    return np.where(d < 3 * sigma, np.exp(-0.5 * (d / sigma) ** 2), 0.0)


def mirrored(move, co):
    """A left-side move made symmetric: x flips sign on the right."""
    out = np.array(move, float)
    out[:, 0] *= np.sign(co[:, 0])              # a midline point cannot move sideways
    return out


def flews_key(co, groups, k, lip_z):
    """fit.flews: k = -1 tucked tight (the rows over the lip pulled up 3 mm), +1 hanging flews and jowls (the
    lip line and both rows dropped 8 mm and out 6 mm (outside the lower lip, which sits 4 mm in), most at the mouth corner, least under the nose).
    The upper cavity's first ring drops with the lip, so the mouth stays a closed slit."""
    w = np.zeros(len(co))
    for name in ("loops.flews", "mouth.upper"):       # the cavity's upper rings follow less the deeper they are
        for v, share in groups.get(name, {}).items():
            w[v] = max(w[v], share)
    back = np.clip((co[:, 1] + 566) / 90.0, 0.25, 1.0)          # 0.25 under the nose .. 1 at the corner
    # .. and back to 0 AT the corner, where the upper lip meets the lower: a corner dropped onto a lower lip
    # that stays put folded the corner faces (1b: 108 crossings).
    corner_y = max(co[v, 1] for v, s in groups["mouth.upper"].items() if s == 1.0)
    back *= np.clip((corner_y - co[:, 1]) / 18.0, 0, 1)
    w *= back * (co[:, 2] < np.array([lip_z(y) for y in co[:, 1]]) + 25)
    if k < 0:
        return co + np.outer(w, (0, 0, 3.0 * -k))
    return co + mirrored(np.outer(w, (6.0 * k, 0, -8.0 * k)), co)


def expression_keys(co, groups, frame, mouth_corner, head):
    """{name: points} for EXPRESSIONS, each moving only `head` (bool per point) and symmetric.
    frame is the LEFT eye's (centre, gaze, corner axis, up); mouth_corner the left corner, mm."""
    c, n, a, b = (np.asarray(v, float) for v in frame)
    R = EYE_R
    keys = {}
    brow = c + b * (R + 9) + n * 3
    keys["brow-raise"] = np.outer(bump(co, brow, 14), (0, 0, 3.5))
    inner, outer = c - a * 9 + b * (R + 7), c + a * 13 + b * (R + 5)
    keys["brow-worried"] = np.outer(bump(co, inner, 10), (0, 0, 3.0)) - np.outer(bump(co, outer, 10), (0, 0, 1.5))
    snarl = np.array((38.0, -520.0, mouth_corner[2] + 18))
    keys["snarl"] = np.outer(bump(co, snarl, 16), (0, 0, 4.0))
    keys["smile"] = mirrored(np.outer(bump(co, mouth_corner, 11), (1.0, 4.0, 2.0)), co)
    keys["cheek-puff"] = mirrored(np.outer(bump(co, (56.0, -490.0, 625.0), 20), (4.0, 0, 0)), co)
    flare = np.zeros_like(co)
    for name in ("nostril.L", "nostril.R"):
        ids = list(groups.get(name, {}))
        if ids:
            mid = co[ids].mean(axis=0)
            flare[ids] = (co[ids] - mid) * [0.35, 0, 0.35]
    keys["nostril-flare"] = flare
    return {name: co + move * head[:, None] for name, move in keys.items()}
