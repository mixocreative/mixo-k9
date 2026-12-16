"""RETOPO FACE - plan step R2 (DECISIONS D-FACE-R2): the eyes and the mouth cut into a retopologised head (R1,
retopo_head.py). Open round eyes at the photo's place and size with lid loops, a socket and a separate eyeball.
The mouth stays closed by default (owner, 2026-12-15: a person cuts the mouth); --mouth adds the automatic cut:
a mouth line under the flews with the cavity (lip roll, palate and floor, throat) and a tongue shell, lips closed
at rest. No rig (R3).

  B = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup
  B <r1.blend> --python blender/reference/photo_sheet.py -- "<Breed>" <id> <prefix> --show "<Breed>_r1"   (the cameras)
  B <r1.blend> --python blender/retopo_face.py -- "<Breed>" --out <r2.blend> --cams <prefix>.json [--breed-id id] [--mouth]
      Prints one JSON line (the gates); saves <r2.blend> with `<Breed>_r2` (cage + Subdivision, then the
      target's detail as a Multires away from the cut), for reference/photo_sheet.py --show "<Breed>_r2".
  B <r1.blend> --python blender/retopo_face.py -- "<Breed>" --cut-ready --out <cr.blend> --cams <prefix>.json
      D-CUT-FIRST: the nose and lip loops only, no eye cut; `<Breed>_r1` replaced by that cage (Subdivision, no
      detail) for the owner's mouth cut. R2 then runs on the cut file as above: it sees `k9_cut_ready` and
      cuts the eyes only (the loops are in).

What it does (one function each):
  1. eye_frame: the eye's place from the photos (the eye landmark triangulated through the photo sheet's cameras,
     photo_marks), carried onto the target's skin; its opening from the head-front photo (face_cut.opening_mm);
     the gaze forward and a little out (EYE_GAZE).
  2. cut_eye: the R1 eye patch (k9_r1_eye_rims: a 3 x 2 patch inset twice) is opened; its two inset rings
     become the outer lid and the supporting loop on face_v2's lens rings (the v2 base's lid rule, D-FACE-1),
     then the margin, the inner lid, the socket wall and its 3 x 2 back cap are grown; the eyeball is face_v2's
     quad sphere (iris group). Groups as the base names them (lid.upper.L, lid.margin.upper.L, eye.socket.L, ...).
  3. mouth_loop / lay_lip_line / cut_mouth: the lip line is the TARGET's, the lower edge of the hanging flews
     (face_cut.overhang_edge on ray profiles); the lowest front edge loop above it that reaches the mouth corners
     (MOUTH_CORNER: under the eye) is laid on that edge and just under and behind it (LIP_UNDER), the rows round
     it following (face_cut.follow_z); the band under it deleted (face_cut.band_below); the lower lip sealed in
     behind and just over the upper's edge, inside the target's jaw (LIP_TUCK, LIP_IN); the cavity grown
     (face_cut.cavity_rings, kept off the skin by clear_of_skin) and closed; a tongue shell
     (face_cut.tongue_rings) on its floor. Groups mouth.upper / mouth.lower / tongue.ring.k.
  4. paint_eyes: a dark eyeball material (photo_sheet draws a shown mesh with its materials).
  5. gates: all quads, watertight skin, symmetry, crossings (skin, each eyeball and the tongue against the skin
     and themselves), eyeball clearance to the lids at rest, the tongue in its cavity.
Traps:
  - R1's vertex INDICES (eye rims, neck ring) are read from vertex groups when the cage has them (stored_ids): the
    cut-ready cage writes groups, since the owner's deleted mouth faces renumber the vertices (D-CUT-FIRST).
  - face_v2 reads its eye size from module globals (EYE_R, EYE_THETA); this file loads its OWN copy of face_v2
    and sets them there, so the v2 base's builds never see this dog's eye.
  - The target's eyes are half shut: the detail (retopo_head.add_detail) is kept off the cut's own faces (lids,
    socket, lip roll, cavity: cut_surface) and a DETAIL_KEEP_OUT band round them, or the Multires lays Hunyuan's
    closed lids back over the opened eye. Only that band: R2 kept it 10 mm off every cut vertex (eyeballs and
    cavity included) and the face lost its wrinkles, brow folds and nose roll (R2b, D-FACE-R2).
"""
import argparse
import importlib.util
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rh = load("retopo_head", os.path.join(HERE, "retopo_head.py"))
rv = rh.rv
fc = load("face_cut", os.path.join(HERE, "face_cut.py"))
ml = load("muzzle_loops", os.path.join(HERE, "muzzle_loops.py"))
cage_v2 = load("cage_v2", os.path.join(HERE, "base_v2", "cage_v2.py"))
fv = load("face_v2_r2", os.path.join(HERE, "base_v2", "face_v2.py"))    # this dog's own copy (see Traps)
pf = rh.pf

PIECE = {"face": 1, "eyeballs": 4, "tongue": 5}   # k9_r1_piece codes past R1's 0 body, 1 head, 2/3 ears
EYE_R_SHARE = 1.25                # eyeball radius over the opening's half width (the opening ~53 deg of the ball)
EYE_GAZE = (0.25, -1.0, 0.0)      # the left eye's gaze before the skin's normal is added (EYE_SKIN of it): forward, a little out
EYE_GAZE_OUT = {"labrador": 0.6}  # per breed, the gaze's outward part over EYE_GAZE's: a Labrador's eyes sit more to the side
                                  # (0.25: 69 skin crossings at the eye, 0.6: none)
EYE_SKIN = 0.35
EYE_PATCH_PULL = 0.8              # eye_frame: eye radii (across the gaze) the photo's eye may lie off the R1 patch before it moves onto it (passing dogs 0.3-0.7,
                                  # failing 0.99-2.1; D-EYE-PATCH)
EYE_FALLBACK_R = 1.6              # eye_frame, no photo eye: radius in patch edges (the passing dogs' radius over the rim's quad edge: 1.5-1.74)
EYE_FALLBACK_H = 0.7              # eye_frame, no photo eye: opening height over width (the photo dogs 0.67-0.8)
SOCKET_DOME = 1.2                 # cut_eye: the socket's back cap domed this share of the ball's radius behind its wall
EYE_ROOM = 2.0                    # cut_eye: mm past the socket wall's sphere the rest of the head is kept
EYE_ROOM_EASE = 0.25              # cut_eye: gaze cosine over which the room eases from the full (behind) to the lid's (in front)
CORNER_SETBACK = 1.5              # cut_eye: mm past the lids' swept outline the skin beside each corner is kept (face_cut.set_back)
SETBACK_BEHIND = 0.9              # cut_eye: share of the margin's corner distance past which the set-back also holds behind the corner line
EYE_ROOM_FRONT = 1.5              # cut_eye: mm past the outer lid's radius the skin in front of the ball is kept
EYE_PROUD = -0.5                  # mm the ball's front stands behind the target's skin point (negative: in front of it; at
                                  # +1.0, the closed lid's bulge, the photo's proud eye read as a hole)
MOUTH_REACH_TOL = 0.15            # mouth_loop's second pass: a loop may stop this share of the nose-to-corner depth short of the corner
MOUTH_CORNER = 1.0                # the mouth corner's depth behind the nose, share of the eye's (side photo: under the eye)
LIP_SHARE = 0.5                   # mouth_loop: the lip line's share of the nose-to-chin drop when the target shows no overhang
LIP_NOSE = 5.0                    # mm under the nose tip the lip probe stops
LIP_PROBE = 30.0                  # mm outside the cage a lip probe ray starts
LIP_WINDOW = (-8.0, 10.0, 0.5)    # lay_lip_line: mm under / over the midline's lip line each slot's edge is looked for, and the step
LIP_ON = 0.75                     # lay_lip_line: mm over the edge the lip vertex sits (on the flews' front, not their underside)
LIP_UNDER = (1.5, 3.0)            # lay_lip_line: mm the lip vertex goes in from the flews' front, and down past their edge
LIP_UNDER_EASE = 20.0             # lay_lip_line: mm before the corners over which LIP_UNDER fades out
LIP_BACK = 10.0                   # lay_lip_line: mm behind the mouth corners the rows' following fades out
LIP_FOLLOW = (10.0, 20.0)         # face_cut.follow_z: mm under / over the old lip row the rows follow it
LIP_TUCK = (0.5, 0.6)             # mm the lower lip sits in behind the upper's edge, and under it. R2c: with the upper lip now
                                  # under the flews' bottom (LIP_UNDER) the lower meets it as a crease; R2b's (3.0, -0.5) put it
                                  # ABOVE a lip left on the flews' front; (1.0, 0.8) put the tongue through the skin (88)
# face_cut.cavity_rings steps (t, palate up, floor, narrow). The floor stays ABOVE the lip line: under a French
# Bulldog's flews the jaw's underside is 0-6 mm below the line (R2's floor at -1.5 mm would cut it); the lower
# lip turns up into the flews' hollow, as a closed short mouth does. R2c: palate 2 mm higher and floor 2 mm lower
# behind the lips, or the tongue met the skin once the lips were lowered (50-125 crossings).
CAVITY = ((0.12, 3.0, -0.5, 0.93), (0.45, 8.5, 0.5, 0.8), (0.85, 9.5, 0.5, 0.6))
LIP_IN = 0.75                     # cut_mouth: mm the lower lip keeps inside the target's jaw
LIP_IN_MAX = 3.0                  # cut_mouth: mm at most the lower lip is sent back to the jaw
CAVITY_CLEAR = 2.5                 # clear_of_skin: mm a cavity point keeps off the skin under and over it
TONGUE_LIFT = 0.6                 # mm between the floor's midline and the tongue's underside
TONGUE_SHARE = (0.4, 0.8)         # the tongue from-to, shares of the way from the lips' front to the throat point (R2c: from
                                  # 0.25, the tongue's tip touched the lowered lips)
TONGUE_HALF = 1.0                 # mm, the tongue's half thickness
TONGUE_WIDTH = 0.35                # the tongue's half width, share of the floor's half width
COAT_RGBA = (0.8, 0.7, 0.58, 1.0)   # paint_eyes: photo_sheet's body colour
EYE_ROW_ANGLE = 80.0              # seat_eye: deg off the gaze past which the skin row round the outer lid ring seats the eye deeper
                                  # (passing dogs 48-78; Golden 91 -> ball through the lids, Schnauzer 101; None: the photo's depth)
EYE_SEAT_MAX = 0.6                # seat_eye: eye radii at most the eye may slide deeper along its gaze
EYE_RGBA = (0.06, 0.04, 0.035, 1.0)
DETAIL_KEEP_OUT = (0.5, 3.5)     # add_detail: mm from the cut's subdivided skin (cut_surface): none nearer, full past the second


# R1's index lists (JSON object properties) and the vertex groups that carry them through a hand edit, in order
# (weight k+1 / n+1: the rim's cyclic order is what fc.ring_inside walks)
IDS_GROUPS = {"k9_r1_eye_rims": ("k9.eye.rim.L", "k9.eye.rim.R"), "k9_r1_neck_ring": ("k9.neck.ring",)}


def stored_ids(obj, key):
    """[[vertex id, ...], ...] R1 stored as `key`: from its vertex groups when present, else the JSON property."""
    names = IDS_GROUPS[key]
    if not all(n in obj.vertex_groups for n in names):
        got = json.loads(obj[key])
        return got if key == "k9_r1_eye_rims" else [got]
    slot = {obj.vertex_groups[n].index: k for k, n in enumerate(names)}
    out = [[] for _ in names]
    for v in obj.data.vertices:
        for g in v.groups:
            if g.group in slot:
                out[slot[g.group]].append((g.weight, v.index))
    return [[i for _w, i in sorted(o)] for o in out]


def store_ids(obj, key, lists):
    for name, ids in zip(IDS_GROUPS[key], lists):
        vg = obj.vertex_groups.new(name=name)
        for k, v in enumerate(ids):
            vg.add([int(v)], (k + 1) / (len(ids) + 1), "REPLACE")


def carry_socket(obj, r1, n_old):
    """A socket breed's R1 data on a new cage that kept R1's first `n_old` vertex ids (R2 and the loops only append)."""
    slot = obj.data.attributes.new("k9_socket_slot", "INT", "POINT")
    src = np.zeros(len(obj.data.vertices), np.int32)
    src[:n_old] = [d.value for d in r1.data.attributes["k9_socket_slot"].data]
    slot.data.foreach_set("value", src)
    for side in ("L", "R"):
        ring = [v.index for v in r1.data.vertices if any(r1.vertex_groups[g.group].name == f"socket.ear.{side}" for g in v.groups)]
        obj.vertex_groups.new(name=f"socket.ear.{side}").add(ring, 1.0, "REPLACE")
    for key in ("k9_r1_ears", "k9_r1_ear_part", "k9_r1_ear_y_cut"):
        obj[key] = r1[key]


def photo_marks(breed_id, cams_path):
    """{name: 3D point} of the photo landmarks (eye.L, nose, chin) triangulated through the cameras the photo
    sheet solved on this dog (photo_sheet.py writes them into its <prefix>.json), and those cameras."""
    seen, views = photo_cams(breed_id, cams_path)
    return pf.triangulate({v: views[v] for v in seen}, seen, ["eye.L", "nose", "chin"]), seen, views


def photo_cams(breed_id, cams_path):
    views = pf.load_views(breed_id)
    got = json.load(open(cams_path))["views"]
    return {v: {"cam": (np.array(c["cam"][0]), c["cam"][1], np.array(c["cam"][2]))} for v, c in got.items() if v in views and "cam" in c}, views


def patch_centre(pts, rim):
    """(centre, outward unit normal) of the R1 eye patch inside `rim` (cage coordinates; the left eye is +x)."""
    c = pts[rim].mean(0)
    n = np.linalg.svd(pts[rim] - c)[2][2]
    return c, (n if n @ np.array((0.25, -1.0, 0.0)) > 0 else -n)


def eye_frame(tg, marks, seen, views, breed_id, patch=None, rim_edge=None, pull=True):
    """(frame (centre, gaze, corner axis, up), radius, (theta along, up), report) of the left eye: the photo's eye
    landmark (triangulated) carried straight back onto the target's skin, the gaze forward and a little out
    (EYE_GAZE plus EYE_SKIN of the skin's normal), the opening's size from the head-front photo's camera.
    `patch` = (centre, normal) of the R1 eye patch (R2 only; cut-ready leaves it None so its output is unchanged, D-EYE-PATCH):
      - the photo's point is moved across the gaze onto the patch centre when it lies over EYE_PATCH_PULL radii off it:
        the lids' rings are laid round the frame while the rim they pair with stays in the patch, and an eye 2 radii
        off its patch folded the skin (Bernese, Corgi, Golden, Yorkshire Terrier: 76-698 head crossings, 0 on the patch);
        (`pull` False on a head that is not cut-ready: the French Bulldog's old-order R1 patch sits 1.2 radii off its photo eye and
        passes R2/R3 there, 115 rest crossings when moved);
      - with no usable photo eye (no head-front camera or mark, or its ray misses the skin: Dachshund, Maltese,
        Greyhound, Toy Poodle, Pomeranian) the eye IS the patch: the point and gaze are the patch's, the opening is
        EYE_FALLBACK_R patch edges (`rim_edge`, mean edge of the quads at the rim) in radius, EYE_FALLBACK_H tall."""
    try:
        point, normal = rh.eye_on_skin(tg["skin"], marks["eye.L"], seen["head-front"]["cam"][0][2])
        w, h = fc.opening_mm(fc.EYE_OPEN_PX[breed_id], views["head-front"]["k"], seen["head-front"]["cam"][1])
        said = {"landmark": np.round(marks["eye.L"], 1).tolist(), "openingMm": [round(2 * w, 1), round(2 * h, 1)]}
    except (KeyError, SystemExit):
        if patch is None:
            raise
        point, normal = patch
        w = rim_edge * EYE_FALLBACK_R / EYE_R_SHARE
        h = EYE_FALLBACK_H * w
        said = {"landmark": "r1-patch", "openingMm": [round(2 * w, 1), round(2 * h, 1)]}
    n = fv.unit(EYE_SKIN * normal + np.array((EYE_GAZE_OUT.get(breed_id, EYE_GAZE[0]),) + EYE_GAZE[1:]))
    radius = EYE_R_SHARE * w
    if patch is not None and pull and said["landmark"] != "r1-patch":
        d = patch[0] - point
        d = d - (d @ n) * n
        said["offPatchR"] = round(float(np.linalg.norm(d)) / radius, 2)
        if np.linalg.norm(d) > EYE_PATCH_PULL * radius:
            point = point + d
            said["pulledMm"] = round(float(np.linalg.norm(d)), 1)
    a = fv.unit(np.array((1.0, 0.0, 0.0)) - n * n[0])
    b = np.cross(n, a)
    b = b if b[2] > 0 else -b
    theta = fc.eye_angles(radius, w, h)
    return (point - n * (radius + EYE_PROUD), n, a, b), radius, theta, said


def rim_edge_len(pts, quads, rim):
    """Mean edge length (mm) of the quads that touch the eye rim: the R1 cell size the eye's fallback radius is read in."""
    touch = quads[np.isin(quads, rim).any(1)]
    return float(np.mean([np.linalg.norm(pts[a] - pts[b]) for f in touch for a, b in zip(f, np.roll(f, -1))]))


def rim_row_angle(pts, quads, rim, centre, gaze):
    """Median angle (deg) off the gaze, seen from `centre`, of the R1 skin row two steps outside the eye's rim:
    the row the outer lid ring (the rim's outside ring, cut_eye's rings[0]) shares its quads with."""
    patch, out1 = fc.ring_inside(quads, rim)
    inner = set(np.unique(quads[patch]).tolist()) | {int(v) for v in rim} | {int(v) for v in out1}
    o1 = {int(v) for v in out1}
    row = {int(v) for q in quads if o1 & set(q.tolist()) for v in q} - inner
    d = pts[sorted(row)] - centre
    return float(np.median(np.degrees(np.arccos(np.clip(d @ gaze / np.linalg.norm(d, axis=1), -1, 1)))))


def seat_eye(frame, pts, quads, rim, radius):
    """The eye's frame slid along its gaze so the brow and cheek row round the outer lid ring sits EYE_ROW_ANGLE
    off the gaze (D-EYE-SEAT): the eye's depth from the CAGE round it, not only from the target's skin point.
    Returns (frame, the row's angle before, the slide in eye radii; + is deeper). Why: where the photo's eye
    point put the ball proud of the R1 brow, the outer lid ring shared quads with skin up to 137 deg off the
    gaze (behind the ball) and Catmull-Clark pulled the subdivided lid through the ball (Schnauzer 0.98 R)."""
    c, n = frame[0], frame[1]
    before = rim_row_angle(pts, quads, rim, c, n)
    if EYE_ROW_ANGLE is None:
        return frame, before, 0.0
    lo, hi = 0.0, EYE_SEAT_MAX * radius        # only deeper (t > 0), which brings the row's angle down; a row in front is left
    for _ in range(30):
        t = 0.5 * (lo + hi)
        if rim_row_angle(pts, quads, rim, c - t * n, n) > EYE_ROW_ANGLE:
            lo = t
        else:
            hi = t
    t = 0.5 * (lo + hi)
    return (c - t * n,) + tuple(frame[1:]), before, t / radius


def cut_eye(cg, rim, frame, side):
    """Open the R1 eye patch inside `rim` and build the lids, socket and eyeball (fv must hold this eye's size)."""
    quads = np.array([f for f in cg.faces if f is not None])
    pts = np.array(cg.co)
    patch, ring1 = fc.ring_inside(quads, rim)
    if len(patch) != 6:
        raise SystemExit(f"cut_eye: the eye patch has {len(patch)} quads, not the R1 3 x 2")
    alive = [i for i, f in enumerate(cg.faces) if f is not None]
    for f in patch:
        cg.faces[alive[f]] = None
    lens = lambda over, scale, beta=None: fv.lens_ring(frame, fv.EYE_R + over, fv.EYE_THETA[1] * scale, beta)
    order = rv.pair_rim(pts[rim], lens(*fv.LID_RINGS[1]))
    rings = [list(np.asarray(ring1)[order]), list(np.asarray(rim)[order])]
    cg.place(rings[0], lens(*fv.LID_RINGS[0]))
    cg.place(rings[1], lens(*fv.LID_RINGS[1]))
    margin_beta = np.radians(fv.lid_pivot()[1])
    for k in (2, 3):
        over, scale = fv.LID_RINGS[k]
        ring, _ = cg.grow(rings[-1], lens(over, scale, margin_beta - fv.INNER_TUCK if k == 3 else None), "face")
        rings.append(ring)
    wall, _ = cg.grow(rings[-1], fv.lid_ring(frame, fv.EYE_R + fv.SOCKET_OVER, 0.0, fv.SOCKET_THETA), "face")
    # the back cap domed further than face_v2's 0.7 R: a subdivided cube-sphere ball keeps only ~0.83 of R, but
    # the cap's middle came in to 7 mm of a 9 mm ball's centre and cut it (206 ball-skin pairs)
    grid, _ = cg.cap_grid(wall, 3, 2, "face", corner=0, bulge=-frame[1] * fv.EYE_R * SOCKET_DOME)
    s = "L" if side > 0 else "R"
    upper, lower = range(1, fv.EYE_SLOTS // 2), range(fv.EYE_SLOTS // 2 + 1, fv.EYE_SLOTS)
    share = (0.85, 1.0, 1.0, 1.0)                 # face_v2.add_eye's: how much of the lid's turn each ring takes
    for name, slots in (("upper", upper), ("lower", lower)):
        cg.tag(f"lid.{name}.{s}", [r[i] for r in rings for i in slots], [w for w in share for _ in slots])
        cg.tag(f"lid.margin.{name}.{s}", [rings[2][i] for i in slots])
    cg.tag(f"eye.socket.{s}", wall + [x for row in grid for x in row if x is not None])
    cg.tag(f"eye.lid-faces.{s}", [x for r in rings[:3] for x in r])
    fv.add_eyeball(cg, frame, side)
    # Room for the socket: the R1 skin round the eye is the target's, laid over half-shut lids further out; the
    # photo's eye sits deeper in the face's turn, and its ball and socket wall stood out through the temple
    # (201 skin crossings, 295 ball-skin). Every other head vertex nearer the ball's centre than the socket
    # wall plus EYE_ROOM is pushed straight out to that distance. In FRONT of the ball's equator only to the
    # outer lid's radius (eased in over EYE_ROOM_EASE of the gaze cosine): pushed to the full room there, the
    # skin round the opening stood 5 mm off the ball as a raised crater rim (R2's "heavy rim").
    lids = {x for r in rings for x in r} | set(wall) | {x for row in grid for x in row if x is not None}
    full = fv.EYE_R + fv.SOCKET_OVER + EYE_ROOM
    front = fv.EYE_R + fv.LID_RINGS[0][0] + EYE_ROOM_FRONT
    head = {v for f, p in zip(cg.faces, cg.piece) if f is not None and p in (1, "face") for v in f} - lids
    for v in head:
        d = cg.co[v] - frame[0]
        r = np.linalg.norm(d)
        w = np.clip(d @ frame[1] / r / EYE_ROOM_EASE, 0, 1)
        room = full + (front - full) * w * w * (3 - 2 * w)
        if r < room:
            cg.co[v] = frame[0] + d * room / r
    # the first skin row beside each corner out of the wedge the lids sweep (face_cut.set_back; D-FACE-R3)
    ids = sorted(head)
    env = [cg.co[v] for r in (rings[0], rings[3], wall) for v in r]      # every ring the blink turns or stretches to the wall
    moved = fc.set_back([cg.co[v] for v in ids], env, frame[0], frame[1], frame[2], fv.lid_pivot()[0], CORNER_SETBACK, SETBACK_BEHIND * np.sqrt((fv.EYE_R + fv.LID_RINGS[2][0]) ** 2 - fv.lid_pivot()[0] ** 2))
    for v, p in zip(ids, moved):
        cg.co[v] = p
    return rings


def lip_profile(skin, p, out, zs):
    """(index, z) of the flews' lower edge (face_cut.overhang_edge) on the target's skin straight in along the
    horizontal direction `out` (unit, outward) at x, y of `p`, at heights `zs` (ascending); with the points hit."""
    hits, depth = [], []
    for z in zs:
        o = np.array((p[0], p[1], z)) + out * LIP_PROBE
        h = skin.ray_cast(Vector(o), Vector(-out), 4 * LIP_PROBE)
        hits.append(np.array(h[0]) if h[0] is not None else None)
        depth.append(h[3] if h[0] is not None else np.nan)
    return (fc.overhang_edge(zs, depth) if len(zs) > 1 else None), hits


def mouth_loop(cg, head_ids, skin, eye_y, need_band=True):
    """(loop corner R -> corner L, lower row) of the mouth. The lip line is the target's: the lower edge of
    the hanging flews on the front midline (lip_profile); the loop is the lowest front edge loop at or above it
    that runs round the muzzle to the corners (MOUTH_CORNER of the eye's depth behind the nose); the box's
    bottom edge row stops at its corner poles. No overhang (a flush lip): LIP_SHARE of the nose-to-chin drop.
    need_band=False (muzzle_loops.lip_curves' retry, which only walks the row): a row with no band under it is taken."""
    pts = np.array(cg.co)
    quads = np.array([f for f in cg.faces if f is not None])
    mid = [i for i in head_ids if abs(pts[i][0]) < 1e-3]
    nose = min(mid, key=lambda i: pts[i][1])
    front = [i for i in mid if pts[i][1] < pts[nose][1] + 0.5 * (eye_y - pts[nose][1]) and pts[i][2] < pts[nose][2]]
    if not front:   # a muzzle shorter than one cell (Pomeranian: the eye 15 mm behind the nose): any chin row in front of the eye
        front = [i for i in mid if pts[i][1] < eye_y and pts[i][2] < pts[nose][2]]
    chin = min(front, key=lambda i: pts[i][2])
    drop = pts[nose][2] - pts[chin][2]
    # the window stops LIP_NOSE under the nose tip: the leather overhangs the philtrum like a lip (overhang_edge's trap)
    edge, _ = lip_profile(skin, pts[nose], np.array((0.0, -1.0, 0.0)),
                          np.arange(pts[nose][2] - 2 * drop, pts[nose][2] - LIP_NOSE, LIP_WINDOW[2]))
    lip_z = edge[1] if edge else pts[nose][2] - LIP_SHARE * drop
    corner_y = pts[nose][1] + MOUTH_CORNER * (eye_y - pts[nose][1])
    nb = rv.neighbours(quads, len(pts))
    tried = []
    # a pointed muzzle's cage has no row at the lip line (two rows 70 mm apart): then the lowest row that runs round to
    # the corners stands in (the closed mouth is cut by muzzle_loops on the target's own line, not on this row)
    starts = [i for i in front if pts[i][2] > lip_z - 1.0]
    if not starts:
        # trap: the "edge" found was the muzzle's underside (3 mm over the chin row), not a flews lip: take the flush rule
        lip_z = pts[nose][2] - LIP_SHARE * drop
        starts = list(front)
    # Two passes (D-ALLDOGS-1): the strict reach first (every earlier breed ends there, same rows, same order), then, when no row
    # reaches the corners, one that stops REACH_TOL short of them (Golden Retriever: 13 mm of 138, its box rows rise to the
    # corners one cell too soon). A row with no quad under it is the cage's bottom row, not a lip (Cocker Spaniel: band_below
    # raised): the next row up is tried instead of stopping the run.
    chosen = None
    for tol in (0.0, MOUTH_REACH_TOL * (corner_y - pts[nose][1])):
        for start in sorted(starts, key=lambda i: pts[i][2]):
            walks = []
            for side in (1, -1):
                nxt = max(nb[start], key=lambda j: side * pts[j][0] - 2 * abs(pts[j][2] - pts[start][2]))
                walks.append(fc.edge_loop(quads, start, nxt, lambda v: pts[v][1] < corner_y - tol))
            tried.append((round(float(pts[start][2]), 1), [round(float(pts[w[-1]][1]), 1) for w in walks]))
            if all(pts[w[-1]][1] >= corner_y - tol for w in walks):
                loop = walks[1][::-1] + walks[0][1:]
                below = lambda q: pts[q][:, 2].mean() < np.mean([pts[v][2] for v in q if v in set(loop)])
                try:
                    band, lower = fc.band_below(quads, loop, below)
                except ValueError:
                    if need_band:
                        continue
                    band, lower = [], []
                chosen = True
                break
        if chosen:
            break
    if not chosen:
        raise SystemExit(f"mouth_loop: no front edge loop above the lip line reaches the mouth corners "
                         f"(lipZ {lip_z:.1f}, cornerY {corner_y:.1f}, nose y {pts[nose][1]:.1f}; start z -> walk end y: {tried})")
    alive = [i for i, f in enumerate(cg.faces) if f is not None]
    for f in band:
        cg.faces[alive[f]] = None
    return loop, list(lower), {"nose": int(nose), "chin": int(chin), "lipZ": round(float(lip_z), 1), "cornerY": round(float(corner_y), 1),
                               "loopVertices": len(loop)}


def lay_lip_line(cg, loop, skin, lip_z, head_ids):
    """The upper-lip loop laid on the target's flews' lower edge: each slot's edge found straight in along its
    horizontal outward direction (lip_profile, heights lip_z + LIP_WINDOW), the heights evened along the loop
    (1-2-1, twice; a slot with no edge takes its neighbours'), mirrored, and each vertex put on the flews'
    front LIP_ON above that edge. The muzzle's rows round it follow in z (face_cut.follow_z), fading out
    LIP_BACK behind the corners. Returns each slot's outward direction.
    Why: R2's first lip line was a cage row cut where it lay, 7-14 mm up the flews' front: a smile slit across
    the muzzle (a muppet). The French Bulldog's line is the flews' lower edge, all round; the R1 box has no row
    there (its rows rise from the front to the corners), so the row is moved, and its neighbours with it."""
    pts = np.array(cg.co)
    centre_y = pts[loop][:, 1].max() + 20.0                   # behind the corners: "out" at the front is forward
    outs = [fv.unit(np.array((p[0], p[1] - centre_y, 0.0))) for p in pts[loop]]
    zs = np.arange(lip_z + LIP_WINDOW[0], lip_z + LIP_WINDOW[1], LIP_WINDOW[2])
    z = np.array([(lip_profile(skin, pts[v], out, zs)[0] or (0, np.nan))[1] for v, out in zip(loop, outs)])
    found = ~np.isnan(z)
    if found.sum() < 3:
        return outs                                           # no flews to lay it on: the cage row as it is
    z = np.interp(np.arange(len(loop)), np.nonzero(found)[0], z[found])
    own = z.copy()                                            # each slot's own edge: its xy is read there
    for _ in range(2):
        z[1:-1] = 0.25 * z[:-2] + 0.5 * z[1:-1] + 0.25 * z[2:]
    z = 0.5 * (z + z[::-1])
    # the corners come all the way down too (R2c): R2b kept 0.6 / 0.35 / 0.15 of their cage height to clear
    # the rows under them, and the rise stood as a nub and a flap at each corner; following by the new place
    # (below) clears those rows instead
    corner_y = pts[loop][:, 1].max()
    new = pts[loop].copy()
    for k, out in enumerate(outs):
        new[k, 2] = z[k]
        # xy on the flews' front over the slot's OWN edge: read at the evened height, a side slot's ray went in
        # under the overhang (7 mm inside) onto the jaw rows already there
        _, hit = lip_profile(skin, new[k], out, [max(z[k], own[k]) + LIP_ON])
        if hit[0] is not None:
            new[k, :2] = hit[0][:2]
        # then down and in onto the flews' rounded bottom (R2c): left on the front just over the edge, the
        # subdivided lip came out 2-4 mm up the flews' front with the target's bulb hanging out below it, so
        # the front read a thin lip ledge over a dark gap
        # eased out over the last LIP_UNDER_EASE mm before the corners: there the bottom rows lie just under
        # the line (taken in full, 45-89 skin crossings round both corners)
        new[k] -= np.append(out[:2] * LIP_UNDER[0], LIP_UNDER[1]) * np.clip((corner_y - new[k, 1]) / LIP_UNDER_EASE, 0, 1)
    # mirrored slot by slot (the loop runs corner R -> corner L): the target is not symmetric, and a lip vertex
    # 2.7 mm off its mirror's place had no mirror for the symmetrize step
    new = 0.5 * (new + new[::-1] * (-1, 1, 1))
    # the rows round it follow in z only. Trap: sliding them back onto the target as well (nearest point, own
    # offset kept) packed the cheek rows under the corners onto the lip slots (180 skin crossings); the cost of
    # not sliding is a small flap under each corner, 2 mm under the target, which the detail does not reach.
    # Each row vertex follows the lip slot nearest its NEW place: by the old one, the bottom rows under the
    # side slots followed the corner slot (lowered less, LIP_UNDER_EASE) and the side lip came down through them (78-89)
    on = set(loop)
    for v in head_ids:
        p = pts[v]
        w = np.clip((corner_y + LIP_BACK - p[1]) / LIP_BACK, 0, 1)
        if v not in on and w > 0:
            k = int(np.argmin(np.linalg.norm(new[:, :2] - p[:2], axis=1)))
            cg.co[v][2] = p[2] + w * (fc.follow_z(p[2], pts[loop[k]][2], new[k][2], LIP_FOLLOW) - p[2])
    for k, v in enumerate(loop):
        cg.co[v] = new[k]
    return outs


def clear_of_skin(points, skin):
    """Cavity points kept CAVITY_CLEAR mm off the target's skin straight under and over them (between the
    two when there is not room for both). Why: under the French Bulldog's flews the jaw's underside runs flat
    1-3 mm under the lip line out to the corners, and the cavity's sides, grown by one rule for the whole
    mouth, lay on it (190-210 skin crossings)."""
    def lift(p):
        down = skin.ray_cast(Vector(p), Vector((0, 0, -1)), 50.0)[3]
        up = skin.ray_cast(Vector(p), Vector((0, 0, 1)), 50.0)[3]
        down, up = (50.0 if d is None else d for d in (down, up))
        if down + up < 2 * CAVITY_CLEAR:
            return 0.5 * (down - up)
        return max(CAVITY_CLEAR - down, 0.0) - max(CAVITY_CLEAR - up, 0.0)
    out = np.array(points, float)
    # each point's lift averaged with its mirror's: the target is not symmetric, the head must be
    out[:, 2] += [0.5 * (lift(p) + lift(p * (-1, 1, 1))) for p in out]
    return out


def cut_mouth(cg, loop, lower, skin, lip_z, head_ids):
    """The lip line laid on the flews' edge, the lower lip tucked in under it (sealed), the cavity rings grown
    and closed, the tongue laid on its floor."""
    outs = lay_lip_line(cg, loop, skin, lip_z, head_ids)
    pts = np.array(cg.co)
    low = []
    for u, out in zip(loop, outs):
        # sealed at rest: the lower lip just behind and under the upper's edge, hidden by it from the front;
        # and never in front of the target's jaw at its height (+LIP_TUCK[0] behind the upper alone stuck out
        # 3 mm past the receding jaw at the front corners as a ledge, with a dark slit over it)
        q = pts[u] - out * LIP_TUCK[0] - np.array((0.0, 0.0, LIP_TUCK[1]))
        _, hit = lip_profile(skin, q, out, [q[2]])
        # at most LIP_IN_MAX back: with the upper lip under the flews' bottom (LIP_UNDER) the jaw at that
        # height lies 15-20 mm back, and a lower lip sent there opened the mouth under the flews
        if hit[0] is not None and -LIP_IN_MAX < (hit[0] - q) @ out < LIP_IN:
            q = hit[0] - out * LIP_IN
        low.append(q)
    low = np.array(low)
    low = 0.5 * (low + low[::-1] * (-1, 1, 1))                # mirrored slot by slot, as the upper lip
    for l, q in zip(lower, low):
        cg.co[l] = q
    ring = ring_lips = list(loop) + list(lower)[::-1]
    corner_y = pts[loop[0]][1]
    lip_z = float(np.mean([pts[v][2] for v in loop]))
    rings = []
    for r_pts in fc.cavity_rings(np.array([cg.at(x) for x in ring]), len(loop), corner_y, lip_z, CAVITY):
        ring, _ = cg.grow(ring, clear_of_skin(r_pts, skin), "face")
        rings.append(ring)
    cg.cap_grid(ring, len(loop) - 1, 1, "face", corner=0, bulge=(0, 3.0, 0))
    half = len(loop)
    slot_w = lambda i: min(1.0, min(i, half - 1 - i) / 3.0)   # 0 at the corners (face_v2.add_mouth's, 3 slots: a short mouth)
    cg.tag("mouth.upper", list(loop) + [r[i] for r in rings for i in range(half)], [1.0] * half + [w for w in (0.6, 0.3, 0.1) for _ in range(half)])
    cg.tag("mouth.lower", list(lower) + [r[i] for r in rings for i in range(half, 2 * half)],
           [slot_w(i) for i in range(half)] + [slot_w(2 * half - 1 - i) for r in rings for i in range(half, 2 * half)])
    # the tongue: from behind the lips toward the throat, lying on the floor's midline (its height read off the
    # floor rings there: one height for the whole mouth put it above the dipping front lip, 52 crossings)
    mid = half + (half - 1 - half // 2)                       # the floor's midline slot in each ring
    floor_mid = np.array([cg.at(r[mid]) for r in [ring_lips] + rings])
    floor = np.array([cg.at(x) for r in rings[1:] for x in r[half:]])
    front_y, back_y = floor_mid[1, 1], floor_mid[-1, 1]
    order = np.argsort(floor_mid[:, 1])
    stations = []
    for share in np.linspace(TONGUE_SHARE[0], TONGUE_SHARE[1], 5)[::-1]:
        y = front_y + share * (back_y - front_y)
        z = np.interp(y, floor_mid[order, 1], floor_mid[order, 2]) + TONGUE_HALF + TONGUE_LIFT
        width = 0.5 * np.ptp(floor[:, 0]) * TONGUE_WIDTH   # the floor rises to the corners: a wider tongue met it
        stations.append((y, z, width * (0.8 + 0.2 * (1 - share)), TONGUE_HALF))
    tongue = []
    for k, r_pts in enumerate(fc.tongue_rings(stations)):
        if tongue:
            ids, _ = cg.grow(tongue[-1], r_pts, "tongue")
        else:
            ids = cg.add(r_pts)
        tongue.append(ids)
        cg.tag(f"tongue.ring.{k}", ids)
    cg.cap_grid(tongue[0], 2, 2, "tongue", corner=1, bulge=(0, 3, 0))
    cg.cap_grid(tongue[-1], 2, 2, "tongue", corner=1, bulge=(0, -3, 0))
    return rings


def paint_eyes(obj, pieces):
    """Two viewport materials, coat and a dark eyeball (photo_sheet draws a shown mesh with materials in their
    colours): a coat-grey ball in its socket read as an empty hole next to the photo's dark eye."""
    for name, colour in (("k9_r2_coat", COAT_RGBA), ("k9_r2_eye", EYE_RGBA)):
        mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        mat.diffuse_color = colour
        obj.data.materials.append(mat)
    obj.data.polygons.foreach_set("material_index", (np.asarray(pieces) == PIECE["eyeballs"]).astype(np.int32))


def cut_surface(obj, faces, pieces, cut):
    """Points of the SUBDIVIDED skin made by the cut (lids, socket, lip roll, cavity: every skin face whose
    corners are all cut vertices), for add_detail's keep-out. Read off the subdivided mesh through a face
    flag (Subdivision carries face attributes to the child faces), since the limit surface lies mm off the cage.
    Why not the cut's cage vertices with a wide radius (R2): a 10 mm reach round every new vertex (eyeballs and
    cavity too) faded the wrinkles over the whole face; only these faces must stay smooth (the target holds
    closed lids and lips there), the band round them a few mm."""
    cut = set(cut.tolist())
    flag = np.array([p in (0, 1) and all(v in cut for v in f) for f, p in zip(faces.tolist(), pieces)], np.int32)
    attr = obj.data.attributes.new("k9_r2_cut", "INT", "FACE")
    attr.data.foreach_set("value", flag)
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    on = np.array([d.value for d in me.attributes["k9_r2_cut"].data], bool)
    ids = np.unique([v for p, o in zip(me.polygons, on) if o for v in p.vertices])
    out = np.array([me.vertices[int(i)].co[:] for i in ids])
    ev.to_mesh_clear()
    obj.data.attributes.remove(obj.data.attributes["k9_r2_cut"])
    return out


def oriented(faces, pieces, co, socket=False):
    """Each piece group wound outward on its own (cage_v2.orient per closed part): skin, each eyeball, tongue. On a socket
    breed (D-HEAD-EARS) the ears are open at the root and welded to the head's rings, so they wind with the skin."""
    faces, pieces = [list(f) for f in faces], np.asarray(pieces)
    groups = ([np.isin(pieces, (0, 1, 2, 3))] + [pieces == 5]) if socket else [np.isin(pieces, (0, 1))] + [pieces == p for p in (2, 3, 5)]
    eyes = np.nonzero(pieces == 4)[0]
    if len(eyes):
        x = np.array([np.mean([co[v][0] for v in faces[f]]) for f in eyes])
        for s in (1, -1):
            m = np.zeros(len(faces), bool)
            m[eyes[np.sign(x) == s]] = True
            groups.append(m)
    for m in groups:
        ids = np.nonzero(m)[0]
        if len(ids):
            for i, f in zip(ids, cage_v2.orient([faces[i] for i in ids], co)):
                faces[i] = list(f)
    return np.array(faces)


def gates(obj, quads, pieces, mirror, tg, eyes, socket=False):
    pts, tris, piece, normals = rh.evaluated(obj)
    cage = rh.coords(obj.data)
    out = {"allQuads": bool(quads.shape[1] == 4), "quads": {k: int((pieces == p).sum()) for k, p in
                                                               (("body", 0), ("head", 1), ("earL", 2), ("earR", 3), ("eyeballs", 4), ("tongue", 5))}}
    shown = (0, 1, 2, 3) if socket else (0, 1)         # socket breed: the ears are welded to the head's sockets, watertight only with them
    out["skinOpenEdges"] = rv.open_edges(quads[np.isin(pieces, shown)])
    out["skinInvertedEdges"] = rv.inverted_edges(quads[np.isin(pieces, shown)])
    for p, name in ((4, "eyeballs"), (5, "tongue")):
        out[f"{name}OpenEdges"] = rv.open_edges(quads[pieces == p])
    groups = {"skin": (0, 1), "earL": (2,), "earR": (3,), "eyeballs": (4,), "tongue": (5,)}
    out["crossings"] = rh.crossings(pts, tris, piece, {**groups, "head": (1,), "headEars": (1, 2, 3)} if socket else groups)
    if socket:
        c = out["crossings"]
        c["earVsHead"] = c.pop("headEars") - c["head"] - c["earL"] - c["earR"]
    # the shells against the skin: an eyeball through a lid, the tongue through the floor or the chin
    skin_tree = rh.BVHTree.FromPolygons([tuple(p) for p in pts], tris[np.isin(piece[tris], (0, 1)).all(1)].tolist())
    for p, name in ((4, "eyeballSkin"), (5, "tongueSkin")):
        shell = rh.BVHTree.FromPolygons([tuple(x) for x in pts], tris[(piece[tris] == p).all(1)].tolist())
        out[name] = len(skin_tree.overlap(shell))
    out["symmetryMm"] = round(float(np.abs(cage[mirror] * (-1, 1, 1) - cage).max()), 5)
    # eyeball clearance at rest: the subdivided ball's surface to the nearest lid / socket point (mm)
    ball = pts[piece == 4]
    clear = [float(np.linalg.norm(np.array(skin_tree.find_nearest(Vector(b))[0]) - b)) for b in ball]
    out["eyeballClearMm"] = round(min(clear), 3)
    # the tongue in its mouth: each tongue vertex's nearest skin must be the cavity's (the mouth groups, carried
    # onto the subdivided mesh), not the chin or the cheek it would show through. (An inside-the-skin test is
    # wrong here: the cavity is open to the air through the lips, so a tongue in it is OUTSIDE the solid.)
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m = ev.to_mesh()
    names = {g.index for g in obj.vertex_groups if g.name.startswith("mouth.")}
    cavity = np.array([any(e.group in names for e in v.groups) for v in m.vertices])
    ev.to_mesh_clear()
    skin_tris = tris[np.isin(piece[tris], (0, 1)).all(1)]
    out["tongueOffCavity"] = int(sum(1 for t in pts[piece == 5] if not cavity[skin_tris[skin_tree.find_nearest(Vector(t))[2]]].any()))
    out["eyes"] = eyes
    return out


def hole_faces(faces, fpiece, socket):
    """Vertices of the skin faces round the owner's mouth hole (D-CUT-FIRST: cut before R2), kept out of the detail like
    the cut's own faces. Why: fitted to the target's CLOSED lips, the detail bent the border's faces and the lip rolls
    mouth_from_cut grows from it crossed them (Beagle: 19 new crossings at rest; none when the detail came before the cut)."""
    shown = np.isin(fpiece, (0, 1, 2, 3) if socket else (0, 1))
    rim = {v for e, f in rv.edge_faces(faces[shown]).items() if len(f) == 1 for v in e}
    return {int(v) for q in faces[shown].tolist() if rim.intersection(q) for v in q}


def cut_ready(args, breed_id, r1, tg, cg, pts, quads, rims, neck, socket):
    """D-CUT-FIRST: the R1 cage with the nose and lip loops (muzzle_loops) and NO eye cut, saved as `<Breed>_r1` for the
    owner's mouth cut; R2 runs on the cut file afterwards. The R1 eye patches and the ring round them are left whole
    (the loops' window skips them), so R2's cut_eye still finds its 3 x 2 patch. With no head-front photo the eye's depth
    for the loops is the R1 eye patch's (its rims' mean y), so a breed without one gets a cut-ready
    head too (lip loops only, muzzle_loops.add_muzzle_loops). With a head-front photo the depth is R2's own photo eye,
    so the loops fall where R2's run put them. Prints the cut-ready gates and saves --out."""
    skip = set()
    for rim in rims:
        inside, _ = fc.ring_inside(quads, rim)
        skip |= {int(v) for f in inside for v in quads[f]} | {int(v) for v in rim}
    seen, views = photo_cams(breed_id, args.cams)
    eye_y, eye_from = float(pts[np.concatenate(rims)][:, 1].mean()), "r1-patch"   # no usable photo eye: the R1 eye patch
    if "head-front" in seen:                   # the eye R2 will cut: the loops' window and mouth corners then match R2's own run
        try:                                   # (the R1 patch is 7 mm deeper on the Beagle and walled off its lip curves)
            marks = pf.triangulate({v: views[v] for v in seen}, seen, ["eye.L", "nose", "chin"])
            frame, radius, _theta, _said = eye_frame(tg, marks, seen, views, breed_id)
            eye_y, eye_from = float(seat_eye(frame, pts, quads, rims[0], radius)[0][0][1]), "photo"
        except SystemExit:                     # the photo eye's ray misses the skin (Pomeranian, Toy Poodle): R2's own failure
            pass
    muzzle = ml.add_muzzle_loops(sys.modules[__name__], cg, tg, seen, views, breed_id, eye_y, skip, r1)
    keep = [i for i, f in enumerate(cg.faces) if f is not None]
    faces = [cg.faces[i] for i in keep]
    fpiece = np.array([cg.piece[i] for i in keep])
    co = np.array(cg.co)
    mirror = rh.mirror_by_tree(co, 0.05)
    co = rv.symmetrize(co, mirror)
    faces = oriented(faces, fpiece, co, socket)
    name = r1.name
    r1.name = name + ".src"
    obj = rh.make_object(name, co, faces, fpiece, r1)
    store_ids(obj, "k9_r1_eye_rims", rims)
    store_ids(obj, "k9_r1_neck_ring", [neck])
    obj.vertex_groups.new(name="k9.muzzle.keep").add([int(v) for v in muzzle["keep"]], 1.0, "REPLACE")   # R2's detail keep-out
    if socket:
        carry_socket(obj, r1, len(pts))
    obj["k9_cut_ready"] = 1
    e_pts, tris, piece, _n = rh.evaluated(obj)
    shown = (0, 1, 2, 3) if socket else (0, 1)
    groups = {"head": (1,), "earL": (2,), "earR": (3,)}
    if socket:
        groups["headEars"] = (1, 2, 3)
    c = rh.crossings(e_pts, tris, piece, groups)
    if socket:
        c["earVsHead"] = c.pop("headEars") - c["head"] - c["earL"] - c["earR"]
    g = {"allQuads": bool(faces.shape[1] == 4), "skinOpenEdges": rv.open_edges(faces[np.isin(fpiece, shown)]),
         "skinInvertedEdges": rv.inverted_edges(faces[np.isin(fpiece, shown)]), "crossings": c,
         "symmetryMm": round(float(np.abs(co[mirror] * (-1, 1, 1) - co).max()), 5),
         "headQuads": int((fpiece == 1).sum()), "muzzleNew": len(muzzle["new"]), "pad": muzzle["report"]["pad"] is not None and "padOff" not in muzzle["report"], "eyeFrom": eye_from}
    g["pass"] = bool(g["allQuads"] and g["skinOpenEdges"] == 0 and g["skinInvertedEdges"] == 0 and g["symmetryMm"] == 0.0
                     and c["head"] == 0 and c.get("earVsHead", 0) == 0 and g["muzzleNew"] > 0)
    bpy.data.objects.remove(r1)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=args.out, compress=True)
    print(json.dumps({"k9": "cut-ready", "breed": args.name, **g, "muzzle": muzzle["report"]}))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--out", required=True)
    ap.add_argument("--breed-id", default=None)
    ap.add_argument("--cams", required=True, help="photo_sheet.py's <prefix>.json of the R1 build (its solved cameras)")
    ap.add_argument("--no-detail", action="store_true")
    # owner's decision (2026-12-15, D-FACE-R2): every dog is modelled mouth closed and a person cuts the mouth;
    # the automatic cut (R2b/R2c: lip line, sealed lips, cavity, tongue) stays behind this switch, not deleted
    ap.add_argument("--mouth", action="store_true", help="also cut the mouth (off by default: eyes only)")
    ap.add_argument("--cut-ready", action="store_true", help="D-CUT-FIRST: the nose and lip loops on R1 only, no eyes")
    args = ap.parse_args(argv)
    breed_id = args.breed_id or args.name.lower().replace(" ", "-")
    r1 = bpy.data.objects[f"{args.name}_r1"]
    target = bpy.data.objects[f"{args.name}_target"]
    me = r1.data                                              # the Multires base: the R1 cage
    pts = rh.coords(me)
    quads = np.array([p.vertices[:] for p in me.polygons])
    pieces = np.array([d.value for d in me.attributes["k9_r1_piece"].data])
    rims = stored_ids(r1, "k9_r1_eye_rims")
    neck = stored_ids(r1, "k9_r1_neck_ring")[0]
    ring_c = pts[neck].mean(0)
    ring_n = np.linalg.svd(pts[neck] - ring_c)[2][2]
    ring_n = ring_n if ring_n[1] < 0 else -ring_n
    ears = []
    for p in (2, 3):
        q = quads[pieces == p]
        ids, inv = np.unique(q, return_inverse=True)
        ears.append((pts[ids], inv.reshape(q.shape)))
    socket = r1.get("k9_r1_ears") == "socket"                  # D-HEAD-EARS: catalogue ears welded to the head's sockets
    if socket:
        tg, _plain = rh.socket_target(target, ring_c, ring_n, r1["k9_r1_ear_y_cut"])      # the same skin R1 fitted the head to
    else:
        tg = rh.head_target(target, ring_c, ring_n, rh.ear_cover(rh.coords(target.data), ears))

    cg = cage_v2.Cage()
    cg.co, cg.faces, cg.piece = [np.array(p) for p in pts], [tuple(q) for q in quads.tolist()], pieces.tolist()
    if args.cut_ready:
        return cut_ready(args, breed_id, r1, tg, cg, pts, quads, rims, neck, socket)
    eyes = {}
    # the left eye from the photo; the right one its exact mirror (the target is not symmetric)
    try:
        marks, seen, views = photo_marks(breed_id, args.cams)
    except (KeyError, SystemExit):                        # no second camera sees the eye: eye_frame falls back on the R1 patch
        seen, views = photo_cams(breed_id, args.cams)
        marks = {}
    frame, radius, theta, said = eye_frame(tg, marks, seen, views, breed_id, patch_centre(pts, rims[0]), rim_edge_len(pts, quads, rims[0]), bool(r1.get("k9_cut_ready")))
    fv.EYE_R, fv.EYE_THETA = radius, theta
    frame, row_before, slide = seat_eye(frame, pts, quads, rims[0], radius)
    eyes = {"radiusMm": round(radius, 2), "openingDeg": [round(float(np.degrees(t)), 1) for t in theta], "centre": np.round(frame[0], 1).tolist(), **said,
            "rowAngle": round(row_before, 1), "seatR": round(slide, 3)}
    for side, rim in ((1, rims[0]), (-1, rims[1])):
        cut_eye(cg, rim, frame if side > 0 else tuple(v * (-1, 1, 1) for v in frame), side)
    head_ids = np.unique(quads[pieces == 1]).tolist()
    # the nose and mouth loops (D-MUZZLE-1): after the eyes, before the optional automatic mouth cut; a cut-ready
    # cage (D-CUT-FIRST) has them already, and its nostrils' keep-out comes from its group
    if r1.get("k9_cut_ready"):
        kept = r1.vertex_groups["k9.muzzle.keep"].index
        muzzle = {"new": [], "keep": [v.index for v in me.vertices if any(g.group == kept for g in v.groups)], "report": "cut-ready"}
    else:
        muzzle = ml.add_muzzle_loops(sys.modules[__name__], cg, tg, seen, views, breed_id, eyes["centre"][1],
                                     {v for g, m in cg.groups.items() if g.startswith(("lid.", "eye.")) for v in m}, r1)
    loop, mouth = [], None
    if args.mouth:
        loop, lower, mouth = mouth_loop(cg, head_ids, tg["skin"], eyes["centre"][1])
        cut_mouth(cg, loop, lower, tg["skin"], mouth["lipZ"], head_ids)

    keep = [i for i, f in enumerate(cg.faces) if f is not None]
    faces = [cg.faces[i] for i in keep]
    fpiece = np.array([PIECE.get(cg.piece[i], cg.piece[i]) if isinstance(cg.piece[i], str) else cg.piece[i] for i in keep])
    co = np.array(cg.co)
    mirror = rh.mirror_by_tree(co, 0.05)
    co = rv.symmetrize(co, mirror)
    faces = oriented(faces, fpiece, co, socket)
    obj = rh.make_object(f"{args.name}_r2", co, faces, fpiece, r1)
    paint_eyes(obj, fpiece)
    for name, group in cg.groups.items():
        vg = obj.vertex_groups.new(name=name)
        for v, w in group.items():
            vg.add([int(v)], float(w), "REPLACE")
    if socket:                                                # the sockets' rings keep their ids (R2 only appends): carried from R1
        carry_socket(obj, r1, len(pts))
    # what the cut made or moved: every new vertex, and the moved R1 rings (in the lid and mouth groups)
    cut = np.array(sorted((set(range(len(pts), len(co))) - set(muzzle["new"])) | set(muzzle["keep"]) |
                          {int(v) for g, m in cg.groups.items() if g.startswith(("lid.", "eye.", "mouth.")) for v in m} | hole_faces(faces, fpiece, socket)))
    report = {"k9": "retopo-face", "breed": args.name, "mouth": mouth, "muzzle": muzzle["report"]}
    report.update(gates(obj, faces, fpiece, mirror, tg, eyes, socket))
    if not args.no_detail:
        ears_all = np.vstack([e[0] for e in ears])
        inside = cut_surface(obj, faces, fpiece, cut)
        report["detail"] = rh.add_detail(obj, tg, ring_c, ring_n, [(ears_all, *rh.DETAIL_EAR), (inside, *DETAIL_KEEP_OUT)])
        d = gates(obj, faces, fpiece, mirror, tg, eyes, socket)
        report["detail"].update({k: d[k] for k in ("crossings", "eyeballSkin", "tongueSkin", "eyeballClearMm", "tongueOffCavity")})
    r1.hide_render = True
    if loop:
        obj["k9_r2_mouth_loop"] = json.dumps([int(x) for x in loop])
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=args.out, compress=True)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
