"""FACE RIG V2 - weights by tag, the blink weights, and the face gates of step 1b. Blender side.

Job: make_base_v2 calls skin(), then the gates. Each gate is a number on the review sheet.
  - skin: bone heat on the body, then OVERRIDDEN by part tag wherever bone heat cannot know (plan "The face"):
    eyeballs 100 % eye.L/.R, lids eyelid.* by ring, socket head, tongue by its rings, lower lip and floor jaw
    (easing off to the mouth corners), upper lip and palate never jaw, chin and lower jaw jaw.
  - blink: each lid turns rigidly about the eye's corner line by BLINK_DEG (face_v2 Traps); the gap is
    measured between matched margin vertices after subdivision.
  - gates: crossings at rest and every key end; blink gap and crossings; eye turned +-20 deg against the lids;
    mouth open 25 deg with the tongue out, at rest, short and long muzzle and full flews.
Traps:
  - Bone heat gives the shells inside the head (eyeballs, tongue, the eye socket, the cavity) about 0: never
    trust it there (handoff 2026-12-15 00:40).
  - Crossings between a shell (eyeball, tongue) and anything else are the allowed overlaps (D-EAR-1 /
    plan "In the app"); a crossing inside one shell still counts.
"""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

BLINK_DEG = (76.0, 56.0)          # upper, lower lid turn at blink = 1; make_base_v2 sets it from face_v2.lid_pivot()
BLINK_CLEAR_MM = (0.02, 0.05, 0.08, 0.1, 0.15, 0.2, 0.3)   # clearances tried at the closed blink, smallest first
BLINK_BELOW = 10.0                # the lids meet this many degrees below the gaze: the upper lid does more of the work
EYE_TURN_DEG = 20.0
JAW_OPEN_DEG = 25.0
TONGUE_OUT_DEG = (-2.0, -3.0, -4.0)   # tongue.02-.04 curl down a little on the floor. -8, -10, -12 took the tip out through the chin (quality pass)
MAX_INFLUENCES = 4
SHELLS = ("eyeballs", "tongue")


def coords(mesh):
    out = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get("co", out)
    return out.reshape(-1, 3)


def evaluated(obj):
    return obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data


def group(obj, name):
    """{vertex: weight} of a vertex group (empty if absent)."""
    vg = obj.vertex_groups.get(name)
    if not vg:
        return {}
    return {v.index: g.weight for v in obj.data.vertices for g in v.groups if g.group == vg.index}


def pieces_per_vertex(mesh, names):
    """For each vertex, the k9_piece name of one face it is in (shell islands have only their own)."""
    out = [""] * len(mesh.vertices)
    values = [0] * len(mesh.polygons)
    mesh.attributes["k9_piece"].data.foreach_get("value", values)
    for poly, v in zip(mesh.polygons, values):
        for x in poly.vertices:
            out[x] = names[v]
    return out


# ----------------------------------------------------------------------------------------
# Skin
# ----------------------------------------------------------------------------------------
def skin(body, rig, pieces, lip_mm, hinge_y):
    """Bone heat, then the tag overrides; four influences, summing to 1. Returns (bones, weights)."""
    layer = bpy.context.view_layer
    for obj in layer.objects:
        obj.select_set(False)
    body.select_set(True)
    rig.select_set(True)
    layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    bones = [b.name for b in rig.data.bones if b.name != "root"]
    col = {n: i for i, n in enumerate(bones)}
    co = coords(body.data)
    w = np.zeros((len(co), len(bones)))
    index = {body.vertex_groups[n].index: col[n] for n in bones if n in body.vertex_groups}
    for v in body.data.vertices:
        for g in v.groups:
            if g.group in index:
                w[v.index, index[g.group]] = g.weight
    # The face's own bones take skin by tag only: bone heat spreads the lids, eyes, jaw and tongue over the
    # skin near them, unevenly left and right (1b first try: eyelid.lower 0.71 off its mirror).
    for name in bones:
        if name.startswith(("eye", "eyelid", "tongue", "jaw")):
            w[:, col[name]] = 0
    piece = pieces_per_vertex(body.data, pieces)
    only = lambda verts, bone: (w.__setitem__(verts, 0), w.__setitem__((verts, col[bone]), 1.0))
    head_part = np.array([p in ("head", "face", "socket-caps") for p in piece])
    unweighted = w.sum(axis=1) <= 1e-6
    w[unweighted, col["head"]] = 1.0                 # bone heat's zeros inside the head, and the shells (set below)
    for s in ("L", "R"):
        only(list(group(body, f"eyeball.{s}")), f"eye.{s}")
        only(list(group(body, f"eye.socket.{s}")), "head")
        for lid in ("upper", "lower"):
            g = group(body, f"lid.{lid}.{s}")
            ids = list(g)
            share = np.array([g[x] for x in ids])
            w[ids] = 0
            w[ids, col[f"eyelid.{lid}.{s}"]] = share
            w[ids, col["head"]] = 1 - share
    # The tongue: blended between neighbouring bones' middles, so the skin at each joint is shared by the bone
    # and its parent. Trap: rigid (one bone per vertex) the app's fitJoints finds no shared skin at a tongue
    # joint and leaves it at the Labrador's place on a short muzzle; the curl then turns the squeezed tongue
    # about points ahead of it and out through the chin (quality pass).
    tongue = [i for i, p in enumerate(piece) if p == "tongue"]
    mids = np.array([(rig.data.bones[f"tongue.0{k}"].head_local.y + rig.data.bones[f"tongue.0{k}"].tail_local.y) / 2 for k in range(1, 5)])
    for i in tongue:
        s = np.interp(-co[i, 1], -mids, np.arange(4))
        k = int(min(s, 2))
        w[i] = 0
        w[i, col[f"tongue.0{k + 1}"]] = 1 - (s - k)
        w[i, col[f"tongue.0{k + 2}"]] = s - k
    # The jaw: under the lip line and ahead of the hinge, never the upper lip or palate.
    below = np.clip((np.array([lip_mm(y) for y in co[:, 1]]) - 1.0 - co[:, 2]) / 10.0, 0, 1)
    upper = group(body, "mouth.upper")
    lower = group(body, "mouth.lower")
    reach = jaw_reach(co, upper, hinge_y)
    jaw = reach * below * head_part * jaw_side(body.data, lower, upper, below)
    for x in lower:                       # the lower lip and the cavity floor: the same field, wherever they sit
        jaw[x] = reach[x]
    floor = np.array(sorted(lower))
    for x, depth in upper.items():        # the palate's back rings bend down with the floor under them: a throat, not a V
        if round(depth, 1) in THROAT:
            under = floor[np.argmin(np.sum((co[floor, :2] - co[x, :2]) ** 2, axis=1))]
            jaw[x] = jaw[under] * THROAT[round(depth, 1)]
    rest = w.copy()
    rest[:, col["jaw"]] = 0
    rest[:, col["head"]] += 1e-9
    touched = jaw > 0
    w[touched] = rest[touched] / rest[touched].sum(axis=1, keepdims=True) * (1 - jaw[touched, None])
    w[touched, col["jaw"]] = jaw[touched]
    if (w.sum(axis=1) <= 1e-9).any():
        raise RuntimeError(f"{int((w.sum(axis=1) <= 1e-9).sum())} vertices have no weight")
    w = symmetric(w, co, bones)
    # Keep the MAX_INFLUENCES largest, but never split a tie at the cut: on the midline .L and .R carry the
    # same weight, and keeping one of the two (argsort's column order) broke symmetry (1b: upper_arm 0.18).
    r = np.round(w, 6)
    cut = -np.sort(-r, axis=1)[:, MAX_INFLUENCES - 1:MAX_INFLUENCES]
    keep = (r > cut) | ((r == cut) & ((r >= cut).sum(axis=1, keepdims=True) <= MAX_INFLUENCES))
    keep |= ~keep.any(axis=1, keepdims=True) & (r == r.max(axis=1, keepdims=True))
    w = np.where(keep, w, 0.0)
    w /= w.sum(axis=1, keepdims=True)
    write_weights(body, bones, w)
    return bones, w


# The palate's cavity rings take this share of the jaw weight of the floor under them, by their mouth.upper tag
# (face_v2.add_mouth: 0.6, 0.3, 0.1 from the lip back). Trap (quality round 2): with none, the palate stayed with the head and the floor went with the
# jaw, so the open mouth met at its back in a sharp V; on the short muzzle that V sits just behind the lips
# and read as a crumpled palate.
THROAT = {0.3: 0.2, 0.1: 0.45}
JAW_EASE_MM = 20.0       # the jaw's weight rises from 0 to 1 over this distance ahead of the corner line
JAW_ANGLE = (15.0, 35.0)  # the corner line runs from the mouth corner to this far ahead of the hinge, and below the corner


def jaw_reach(co, upper, hinge_y):
    """0..1 per vertex: how far ahead of the line from the mouth corner down and back to the jaw's angle it
    lies (side view), eased over JAW_EASE_MM, and 0 behind the hinge. Why one field for the lip AND the skin
    under it: the lower lip eased over five slots while the skin under it took the jaw fully, so the skin
    sheared past the lip once the mouth opened (quality pass: 4-38 crossings), and the open jaw hinged like a
    box lid from the corner. Along this line the cheek stretches from the corner to the jaw's angle as a
    dog's does."""
    corner = co[max((v for v in upper if co[v, 0] > 0), key=lambda v: co[v, 1])]
    angle = np.array((hinge_y - JAW_ANGLE[0], corner[2] - JAW_ANGLE[1]))
    d = angle - corner[1:]
    n = np.array((-d[1], d[0])) / np.linalg.norm(d)
    n = n if n[0] < 0 else -n                                  # pointing ahead (toward -y) of the line
    dist = (co[:, 1:] - corner[1:]) @ n
    ease = lambda t: (lambda c: c * c * (3 - 2 * c))(np.clip(t, 0, 1))
    return ease(dist / JAW_EASE_MM) * ease((hinge_y - co[:, 1]) / 20.0)


def jaw_side(mesh, lower, upper, below):
    """1 on the vertices joined to the lower lip by edges that never cross the upper lip nor rise above the lip
    line, else 0. The lip line alone is not enough: the upper lip dips under it at the front, and the skin
    there took the jaw and tore off the face when the mouth opened (1b: 312 crossings)."""
    nbr = [[] for _ in mesh.vertices]
    for e in mesh.edges:
        a, b = e.vertices
        nbr[a].append(b)
        nbr[b].append(a)
    seen, todo = set(lower), list(lower)
    while todo:
        for b in nbr[todo.pop()]:
            if b not in seen and b not in upper and below[b] > 0:
                seen.add(b)
                todo.append(b)
    out = np.zeros(len(mesh.vertices))
    out[list(seen)] = 1.0
    return out


def symmetric(w, co, bones):
    """Weights averaged with their mirror (vertex and bone): bone heat is not exactly symmetric on a symmetric
    mesh (1b: 'snout' 0.66 off on one vertex), and Check refuses 0.01 off."""
    from mathutils import kdtree
    kd = kdtree.KDTree(len(co))
    for i, p in enumerate(co):
        kd.insert(p, i)
    kd.balance()
    pair = np.array([kd.find((-p[0], p[1], p[2]))[1] for p in co])
    swap = lambda n: n[:-2] + {".L": ".R", ".R": ".L"}[n[-2:]] if n.endswith((".L", ".R")) else n
    perm = np.array([bones.index(swap(n)) for n in bones])
    return 0.5 * (w + w[pair][:, perm])


def write_weights(body, bones, w):
    for name in bones:
        vg = body.vertex_groups.get(name) or body.vertex_groups.new(name=name)
        vg.remove(list(range(len(w))))
        i = bones.index(name)
        for v in np.nonzero(w[:, i])[0]:
            vg.add([int(v)], float(w[v, i]), "REPLACE")


# ----------------------------------------------------------------------------------------
# Poses
# ----------------------------------------------------------------------------------------
def pose(rig, turns):
    """turns {bone: (axis 'X'/'Y'/'Z', degrees)}; every other bone at rest."""
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0, 0, 0)
    for name, (axis, deg) in turns.items():
        e = [0.0, 0.0, 0.0]
        e["XYZ".index(axis)] = math.radians(deg)
        rig.pose.bones[name].rotation_euler = e
    bpy.context.view_layer.update()


def blink_turns(s, k=1.0):
    return {f"eyelid.upper.{s}": ("X", BLINK_DEG[0] * k), f"eyelid.lower.{s}": ("X", BLINK_DEG[1] * k)}


def margin_pairs(slots, s):
    """[(upper vertex, lower vertex)] of the lid margin, slot i matched with slot 10 - i across the corner axis."""
    return list(zip([v[0] for v in slots[f"upper.{s}"]], [v[0] for v in slots[f"lower.{s}"]][::-1]))


def blink_gap(body, rig, slots):
    """Largest distance between matched margin vertices on the subdivided, blinked dog (mm), both eyes."""
    pose(rig, {**blink_turns("L"), **blink_turns("R")})
    co = coords(evaluated(body))
    pose(rig, {})
    return max(float(np.linalg.norm(co[u] - co[l])) for s in ("L", "R") for u, l in margin_pairs(slots, s))


# ----------------------------------------------------------------------------------------
# Gates
# ----------------------------------------------------------------------------------------
def tris_of(mesh, names):
    """Both diagonals of every quad (the exporter picks one, this script does not know which) with each
    triangle's piece name."""
    values = [0] * len(mesh.polygons)
    mesh.attributes["k9_piece"].data.foreach_get("value", values)
    tris, piece = [], []
    for poly, v in zip(mesh.polygons, values):
        p = poly.vertices[:]
        new = [(p[0], p[1], p[2])] if len(p) == 3 else [(p[0], p[1], p[2]), (p[0], p[2], p[3]), (p[0], p[1], p[3]), (p[1], p[2], p[3])]
        tris += new
        piece += [names[v]] * len(new)
    return tris, piece


def crossings(mesh, names):
    """Crossing triangle pairs that share no corner, minus the allowed overlaps (a shell against anything else)."""
    points = [v.co.copy() for v in mesh.vertices]
    tris, piece = tris_of(mesh, names)
    tree = BVHTree.FromPolygons(points, tris)
    count = 0
    for a, b in tree.overlap(tree):
        if a < b and not set(tris[a]) & set(tris[b]):
            if piece[a] != piece[b] and (piece[a] in SHELLS or piece[b] in SHELLS):
                continue
            count += 1
    return count


def eye_turn_hits(body, rig, names):
    """Triangles of the eyeball crossing the lids (outer lid, supporting loop, margin) with the eye turned
    +-EYE_TURN_DEG up, down, in and out. Must be 0."""
    worst = 0
    for axis in ("X", "Z"):
        for sign in (1, -1):
            pose(rig, {f"eye.{s}": (axis, sign * EYE_TURN_DEG) for s in ("L", "R")})
            mesh = evaluated(body)
            points = [v.co.copy() for v in mesh.vertices]
            tris, piece = tris_of(mesh, names)
            ball = [t for t, p in zip(tris, piece) if p == "eyeballs"]
            # A lid triangle: on the face, within 25 mm of an eye's centre and outside its ball. The socket
            # wall and the inner lid lie round the back of the ball (the allowed overlap), not in front of it.
            centres = [np.array(rig.data.bones[f"eye.{s}"].head_local) for s in ("L", "R")]
            def is_lid(t):
                m = sum((np.array(points[i]) for i in t), np.zeros(3)) / 3
                return any(EYE_R_MM + 0.3 < np.linalg.norm(m - c) < 25 and (m - c) @ gaze(rig, s) > 0 for c, s in zip(centres, ("L", "R")))
            lids = [t for t, p in zip(tris, piece) if p == "face" and is_lid(t)]
            a, b = BVHTree.FromPolygons(points, ball), BVHTree.FromPolygons(points, lids)
            worst = max(worst, len(a.overlap(b)))
    pose(rig, {})
    return worst


EYE_R_MM = 11.0


def gaze(rig, s):
    b = rig.data.bones[f"eye.{s}"]
    return np.array(b.tail_local - b.head_local) / b.length


def mouth_open_turns():
    turns = {"jaw": ("X", JAW_OPEN_DEG)}
    turns.update({f"tongue.0{k}": ("X", d) for k, d in zip((2, 3, 4), TONGUE_OUT_DEG)})
    return turns


def is_closed(mesh):
    uses = {}
    for p in mesh.polygons:
        for e in p.edge_keys:
            uses[e] = uses.get(e, 0) + 1
    return all(n == 2 for n in uses.values())


def fit_joints(body, rig, key):
    """Move the rig's rest joints as the app does for a fit key at 1 (src/engine/fit/fitJoints.ts): each joint
    by the mean move of the skin it shares with its parent bone (weight x parent weight), a root joint by all
    its skin, a joint sharing none by its parent's move; head and tail move together, so no bone turns.
    Returns the rest (head, tail) per bone to put back with unfit_joints. Why: a pose on a fitted dog turns
    about the fitted joints; with the Labrador's, a short muzzle's jaw and tongue turned about points ahead
    of their own skin (quality pass)."""
    names = [b.name for b in rig.data.bones]
    rest = {n: (rig.data.bones[n].head_local.copy(), rig.data.bones[n].tail_local.copy()) for n in names}
    if not key:
        return rest
    kb = body.data.shape_keys.key_blocks
    delta = np.array([v.co for v in kb[key].data]) - np.array([v.co for v in kb[0].data])
    w = np.zeros((len(delta), len(names)))
    index = {body.vertex_groups[n].index: i for i, n in enumerate(names) if n in body.vertex_groups}
    for v in body.data.vertices:
        for g in v.groups:
            if g.group in index:
                w[v.index, index[g.group]] = g.weight
    total = w.sum(axis=1, keepdims=True)
    w = np.divide(w, total, out=np.zeros_like(w), where=total > 0)
    shift = {}
    for i, n in enumerate(names):                       # bones come parents first
        parent = rig.data.bones[n].parent
        share = w[:, i] * (w[:, names.index(parent.name)] if parent else 1.0)
        shift[n] = share @ delta / share.sum() if share.sum() > 0 else (shift[parent.name] if parent else np.zeros(3))
    with_edit(rig, lambda bones: [setattr(bones[n], "head", rest[n][0] + Vector(shift[n])) or setattr(bones[n], "tail", rest[n][1] + Vector(shift[n])) for n in names])
    return rest


def unfit_joints(rig, rest):
    with_edit(rig, lambda bones: [setattr(bones[n], "head", h) or setattr(bones[n], "tail", t) for n, (h, t) in rest.items()])


def with_edit(rig, fn):
    layer = bpy.context.view_layer
    active = layer.objects.active
    layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    fn(rig.data.edit_bones)
    bpy.ops.object.mode_set(mode="OBJECT")
    layer.objects.active = active


def set_state(body, rig, key, turns):
    """The dog with one fit key at 1 (or none), its joints fitted to it, posed by `turns`. Returns what
    reset_state needs."""
    for kb in body.data.shape_keys.key_blocks[1:]:
        kb.value = 1.0 if kb.name == key else 0.0
    rest = fit_joints(body, rig, key)
    pose(rig, turns)
    return rest


def reset_state(body, rig, rest):
    pose(rig, {})
    unfit_joints(rig, rest)
    for kb in body.data.shape_keys.key_blocks[1:]:
        kb.value = 0.0


def skin_outside(mesh, names, inner=("tongue",)):
    """Vertices of the `inner` pieces that lie outside the dog's outer skin (the head, trunk and the rest, not
    the face's lips and cavity): a tongue showing through the jaw or the chin. The cavity is outside the solid
    too, so a vertex counts only when its NEAREST surface is outer skin and it lies on that skin's outer side."""
    points = [v.co.copy() for v in mesh.vertices]
    tris, piece = tris_of(mesh, names)
    outer = [t for t, p in zip(tris, piece) if p not in SHELLS and p != "face"]
    tree = BVHTree.FromPolygons(points, outer)
    near = BVHTree.FromPolygons(points, [t for t, p in zip(tris, piece) if p not in SHELLS])
    ids = {x for t, p in zip(tris, piece) if p in inner for x in t}
    count = 0
    for v in ids:
        hit = near.find_nearest(points[v])
        out = tree.find_nearest(points[v])
        if out[0] is not None and hit[3] is not None and abs(out[3] - hit[3]) < 1e-6 and (points[v] - out[0]).dot(out[1]) > 0:
            count += 1
    return count


def mouth_open_gate(body, rig, names, keys):
    """{state: crossings} with the mouth open and the tongue out, at rest and at each key in `keys` (a key's
    name, or None for rest), on joints fitted to that key; whether the opened mesh stays closed; and
    {state: tongue vertices outside the outer skin}."""
    out, closed, tongue = {}, True, {}
    for key in keys:
        rest = set_state(body, rig, key, mouth_open_turns())
        mesh = evaluated(body)
        out[key or "rest"] = crossings(mesh, names)
        tongue[key or "rest"] = skin_outside(mesh, names)
        closed &= is_closed(mesh)
        reset_state(body, rig, rest)
    return out, closed, tongue


def set_blink(rig, body, below, clear_mm=0.0):
    """Set BLINK_DEG (signed X turns) so both lids' margins meet `below` degrees under the gaze (None: halfway). Measured on
    the SUBDIVIDED margin: its points sit off the cage's lid plane (pulled by the neighbouring loops), so
    turning by the cage plane's angle left a 0.23 mm gap (1b). Both lid bones share the pivot and X axis
    (the corner line), so one frame measures both. Each lid stops clear_mm / 2 short: margins that meet exactly
    touch along a line, and the triangles either side of a touching line cross. Returns the spread of the
    margin's angles (deg)."""
    global BLINK_DEG
    bone = rig.data.bones["eyelid.upper.L"]
    inv = np.array((rig.matrix_world @ bone.matrix_local).inverted())
    eye = rig.data.bones["eye.L"]
    gaze = inv[:3, :3] @ np.array(eye.tail_local - eye.head_local)   # Bone.vector is in the parent bone's space
    co = coords(evaluated(body))
    angle, reach = {}, []
    for lid in ("upper", "lower"):
        q = co[list(group(body, f"lid.margin.{lid}.L"))] @ inv[:3, :3].T + inv[:3, 3]
        reach.append(np.linalg.norm(q[:, 1:], axis=1).mean())
        rel = np.degrees(np.arctan2(q[:, 2], q[:, 1]) - math.atan2(gaze[2], gaze[1]))
        angle[lid] = (rel + 180) % 360 - 180
    up, lo = angle["upper"].mean(), angle["lower"].mean()
    # below None: the lids meet halfway between their rest margins, so both turn the same angle (rig_face_head, D-BLINK-SMALL)
    target = (up + lo) / 2 if below is None else (-below if up > 0 else below)
    short = math.degrees(clear_mm / 2 / min(reach))
    BLINK_DEG = (target - up + short * np.sign(up), target - lo + short * np.sign(lo))
    return float(max(np.ptp(angle["upper"]), np.ptp(angle["lower"])))


def jaw_sign(rig, body):
    """+1 if turning the jaw by +X opens the mouth (the chin goes down), else -1."""
    lower = list(group(body, "mouth.lower"))
    rest = coords(evaluated(body))[lower, 2].mean()
    pose(rig, {"jaw": ("X", 10)})
    turned = coords(evaluated(body))[lower, 2].mean()
    pose(rig, {})
    return 1 if turned < rest else -1
