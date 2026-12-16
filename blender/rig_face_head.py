"""RIG FACE HEAD - plan step R3a (D-FACE-R3): the eye and lid bones on a per-dog retopo head. Blender side.

Job: take a retopo_face.py build (<Breed>_r2 with its eyeballs, lid loops and vertex groups, plus the
<Breed>_rig copy of the master skeleton), put eye.L/.R at each eyeball's centre and eyelid.upper/lower.L/.R
on the eye's corner line, weight the eyeballs and lid rings by their groups, add the Armature after the
Multires, then run base v2's lid gates (face_rig_v2, D-FACE-1) on the SUBDIVIDED dog:
  - blink: both lids turn rigidly about the corner line until the margins meet, each lid stopping the
    smallest clearance short at which nothing crosses (gate: gap <= 0.1 mm, 0 crossings round the eyes)
  - eye turned +-20 deg up, down, in, out: the ball against the lids (gate: 0 hits)
  - rest: the armature at rest moves no vertex (gate: 0.0 mm)
No mouth: the person's mouth is rigged later (D-MOUTH-1). Weights are the lid groups' own (share 0.85 / 1 on
the lid rings; the rest of a lid vertex's weight stays with the head, which R3b skins).
Run:  B <r2.blend> --python rig_face_head.py -- "<Breed>" --out <r3a.blend> [--shots <dir>]
Traps:
  - Multires does NOT keep the cage's vertex order (the first N evaluated vertices are up to 30 mm off the
    cage's), so face_rig_v2's index-based margin lookup cannot be used. Margins are found on the evaluated mesh by
    their carried vertex group (weight 1) and the gap is measured to the other lid's margin POLYLINE: nearest
    vertex to vertex would read the stagger of the subdivision as a gap.
  - face_rig_v2 reads face pieces from a `k9_piece` attribute with its own names; the r2 mesh has
    `k9_r1_piece` codes. A temporary copy is made and removed before saving.
  - The right eye's bones are the left's mirrored with the roll mirrored (as base v2's fit_rig): the same
    signed turn then moves both eyes as mirror images.
"""
import argparse
import importlib.util
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, *path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, *path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fr = load("face_rig_v2", "base_v2", "face_rig_v2.py")
lg = load("lid_geometry", "lid_geometry.py")

PIECE_NAMES = ["body", "face", "earL", "earR", "eyeballs", "tongue"]   # retopo_face.PIECE codes 0..5 (1 = head, lids included)
BONE_LEN = 25.0                      # mm, as base v2's fit_rig
NEAR_EYE_MM = 45.0                   # a crossing counts when its triangle lies this near an eye's centre
# Tuned on the Labrador (crossings at half blink, both dogs 0): a few rings of skin turning with the lid and the
# rings eased to 0 at the corners. Without them the half-weight outer ring swept into the fixed R1 skin (700-800).
SKIN_REACH_MM = 14.0      # skin this near the outer ring turns with it, eased out (R3f: with the corner creases this plus CORNER_EASE gives 0 crossings)
INNER_EASE = 1.0          # the same for the rings next to the margin (rings 1 and 3, weight 1)
CORNER_LINE = 0.2         # crease_corners: eye radii from the corner line a corner-column vertex may lie (0.6 mm missed the Collie's last one, 1.7 mm off: 16 rest crossings)
CORNER_EASE = 1.0         # a lid ring's (not the margin's) weight eases to 1 - this at the corners, smoothstep over the line's half length
                          # (1.0, was 0.8: past a corner the two lids' outer rings turn opposite ways and met: Beagle 20 crossings at 0.9)
# base v2's list stops at 0.3 mm; R2 corners need more (R3d: 0 crossings from 1.5 mm, gap then 1.8 mm), tried only after it
EXTRA_CLEAR_MM = (0.6, 1.0, 1.5, 2.5)
KEY_CLEAR_MM = (0.05, 0.1, 0.025)   # clearances the close key's margin target is tried at, in turn
# The lids meet halfway (face_rig_v2.set_blink below=None), not BLINK_BELOW (10 deg) under the gaze: the upper lid then
# turned 80 deg against the lower's 60 and its corner rolled over its own margin (Beagle, Collie). Equal turns: 0.
MEET_BELOW = None
GATES = {"blinkGapMm": 0.1, "blinkCrossings": 0, "eyeTurnHits": 0, "restMoveMm": 1e-3}


def cage_group(obj, name):
    """{cage vertex: weight} of a vertex group."""
    gi = obj.vertex_groups[name].index
    return {v.index: g.weight for v in obj.data.vertices for g in v.groups if g.group == gi}


def eval_group(obj, name, least=0.999):
    """{evaluated (subdivided) vertex: weight >= least} of a group: Multires carries groups to its vertices."""
    gi = obj.vertex_groups[name].index
    me = fr.evaluated(obj)
    return {v.index: g.weight for v in me.vertices for g in v.groups if g.group == gi and g.weight >= least}


def crease_corners(obj, geoms, weight=1.0):
    """Crease the cage edges between each eye's corner vertices (on the corner line, ring 0 to the inner ring).

    Why: a corner vertex is shared by the upper and lower lid, so Catmull-Clark averages the two lids there and the
    corner wedge crosses itself on a blink. A crease keeps the corner a sharp column instead of a blend (R3f; the
    own-vertex-per-lid duplication the brief asked for was not needed once the crease and the eased weights were in).
    Side effects: writes the `crease_edge` attribute, turns on the Multires modifier's use_creases. Returns the edge count."""
    co = fr.coords(obj.data)
    corner = set()
    for g in geoms.values():
        d = co - g["pivot"]
        u = d @ g["axis"]
        r = np.linalg.norm(d - np.outer(u, g["axis"]), axis=1)
        corner |= set(np.nonzero((r < CORNER_LINE * g["radius"]) & (np.abs(u) > g["reach"] * 0.9) & (np.abs(u) < g["reach"] * 1.3))[0].tolist())
    attr = obj.data.attributes.get("crease_edge") or obj.data.attributes.new("crease_edge", "FLOAT", "EDGE")
    n = 0
    for e in obj.data.edges:
        if e.vertices[0] in corner and e.vertices[1] in corner:
            attr.data[e.index].value = weight
            n += 1
    for m in obj.modifiers:
        if m.type == "MULTIRES":
            m.use_creases = True
    return n


def eye_geometry(obj, side):
    """Everything one eye's bones need, from the cage: centre, gaze, corner pivot and axis, each lid's direction."""
    co = fr.coords(obj.data)
    ids = lambda n: sorted(cage_group(obj, n))
    margin = {lid: co[ids(f"lid.margin.{lid}.{side}")] for lid in ("upper", "lower")}
    centre, gaze = lg.ball_frame(co[ids(f"eyeball.{side}")], co[ids(f"eyeball.iris.{side}")])
    pivot, axis = lg.corner_line(margin["upper"], margin["lower"], centre)
    rho = float(np.linalg.norm(np.vstack(list(margin.values())) - centre, axis=1).mean())   # the margin ring's sphere
    return {"centre": centre, "gaze": gaze, "pivot": pivot, "axis": axis,
            "reach": math.sqrt(rho ** 2 - float(np.linalg.norm(pivot - centre)) ** 2),   # pivot to a corner along the line
            "radius": float(np.linalg.norm(co[ids(f"eyeball.{side}")] - centre, axis=1).mean()),
            "dir": {lid: lg.lid_direction(margin[lid], pivot, axis) for lid in margin}}


def place_bones(rig, g):
    """eye.L, eyelid.upper.L, eyelid.lower.L from the left eye's geometry g; the right side mirrored (names and
    parents are the skeleton's own). Lid roll puts bone X on the corner line (Z = axis x Y)."""
    joints = {"eye.L": (g["centre"], g["centre"] + g["gaze"] * BONE_LEN, Vector((0, 0, 1)))}
    for lid in ("upper", "lower"):
        tail = g["pivot"] + g["dir"][lid] * BONE_LEN
        joints[f"eyelid.{lid}.L"] = (g["pivot"], tail, Vector(np.cross(g["axis"], g["dir"][lid])))

    def edit(bones):
        for name, (head, tail, roll) in joints.items():
            for flip, side in ((np.ones(3), "L"), (np.array((-1.0, 1, 1)), "R")):
                bone = bones[name[:-1] + side]
                bone.head, bone.tail = Vector(head * flip), Vector(tail * flip)
                bone.align_roll(Vector(np.array(roll) * flip))
    fr.with_edit(rig, edit)


def weight_by_group(obj, geoms):
    """Eyeballs 100 % their eye bone; each lid ring its lid bone by the ring's own group weight (cut_eye's 0.85 / 1)
    eased toward the corners (CORNER_EASE); the skin within SKIN_REACH_MM of the outer ring follows the lid of
    its nearest outer-ring vertex, easing out smoothly; what is not a bone's share goes to the head bone.
    Traps:
      - The Armature modifier NORMALISES a vertex's weights over its bones, so 0.2 on one bone moves the vertex as
        fully as 1.0 (first try: the same 816 crossings at every outer-ring share). base v2's skin() sets the
        head's remainder the same way.
      - The margin keeps weight 1 to the corner (the lids must meet); the rings round it are eased, else the
        wedge of faces at each corner is sheared between a fixed corner and a fully turned margin."""
    co = fr.coords(obj.data)
    # the socket lining (eye.socket) is NOT kept out of the reach: held still, the lid turned into it (Beagle: 120 of the
    # blink's crossings, the lining at 0.93 eye radii against the lid at 1.15). The Labrador passed only by a wider gap.
    eye_groups = {g.index for g in obj.vertex_groups if g.name.startswith(("lid.", "eye.", "eyeball")) and not g.name.startswith("eye.socket")}
    bare = lambda v: not any(g.group in eye_groups for g in obj.data.vertices[v].groups)
    got = {}                                              # {vertex: {bone: weight}}
    for side, g in geoms.items():
        for v, w in cage_group(obj, f"eyeball.{side}").items():
            got.setdefault(v, {})[f"eye.{side}"] = w
        outer = []
        margin_ids = {v for lid in ("upper", "lower") for v in cage_group(obj, f"lid.margin.{lid}.{side}")}
        for lid in ("upper", "lower"):
            for v, w in cage_group(obj, f"lid.{lid}.{side}").items():
                if w < 1:
                    outer.append(v)
                if v not in margin_ids:
                    t = np.clip(abs((co[v] - g["pivot"]) @ g["axis"]) / g["reach"], 0, 1)
                    w *= 1 - (CORNER_EASE if w < 1 else INNER_EASE) * t * t * (3 - 2 * t)
                got.setdefault(v, {})[f"eyelid.{lid}.{side}"] = w
        near = np.linalg.norm(co[:, None, :] - co[outer][None], axis=2)
        dist, which = near.min(axis=1), near.argmin(axis=1)
        for v in np.nonzero((dist > 0) & (dist < SKIN_REACH_MM))[0]:
            if bare(int(v)) and v not in got:
                t = dist[v] / SKIN_REACH_MM
                bone, w = next((b, w) for b, w in got[outer[which[v]]].items() if b.startswith("eyelid"))
                got.setdefault(int(v), {})[bone] = w * (1 - t * t * (3 - 2 * t))
    for bone in sorted({b for d in got.values() for b in d} | {"head"}):
        obj.vertex_groups.get(bone) or obj.vertex_groups.new(name=bone)
    for v, d in got.items():
        for bone, w in d.items():
            obj.vertex_groups[bone].add([v], w, "REPLACE")
        if not any(b.startswith("eye.") for b in d):
            obj.vertex_groups["head"].add([v], max(0.0, 1 - sum(d.values())), "REPLACE")


def set_keys(obj, value):
    """Every blink-close key to `value` (0 when the obj has none)."""
    if obj.data.shape_keys:
        for kb in obj.data.shape_keys.key_blocks[1:]:
            if kb.name.startswith("expr.blink-close"):
                kb.value = value


def add_close_keys(obj, rig, bones_deg, margin_deg):
    """expr.blink-close.L / .R (base v2's expr.<name>, head-only and sparse: only the margin vertices move): each lid's margin
    turned about its corner line by the angle the bones lack to close it (margin_deg - bones_deg), in REST space, so
    bones at bones_deg plus the key at 1 put the margin where margin_deg would. Why: the bones' clearance is 1.5 mm
    (the smallest at which the R2 corner wedge does not cross); the key closes the last slit on the margin only.
    Returns the keys' names."""
    co = fr.coords(obj.data)
    if not obj.data.shape_keys:
        obj.shape_key_add(name="Basis")
    names = []
    for side in ("L", "R"):
        pts = co.copy()
        for lid, i in (("upper", 0), ("lower", 1)):
            m = np.array(rig.data.bones[f"eyelid.{lid}.{side}"].matrix_local)
            ids = sorted(cage_group(obj, f"lid.margin.{lid}.{side}"))
            pts[ids] = lg.rotate_about(co[ids], m[:3, 3], m[:3, 0], math.radians(margin_deg[i] - bones_deg[i]))
        key = obj.shape_key_add(name=f"expr.blink-close.{side}")
        key.data.foreach_set("co", pts.astype(np.float32).ravel())
        key.value = 0.0
        names.append(key.name)
    return names


def eye_crossings(obj, centres):
    """Skin triangle pairs (head and body, not the eyeballs) that cross, share no corner and lie within
    NEAR_EYE_MM of an eye: the blink's gate. One diagonal per quad (Blender's own, as retopo_face's gates):
    both diagonals of a bent quad cross each other's neighbours without the surface doing so (18 at rest). The
    body's own crossings (the Labrador's tail root) are not this rig's business."""
    me = fr.evaluated(obj)
    me.calc_loop_triangles()
    pts = fr.coords(me)
    piece = np.array([d.value for d in me.attributes["k9_r1_piece"].data])
    tris = [(tuple(t.vertices), piece[t.polygon_index]) for t in me.loop_triangles]
    skin = [v for v, p in tris if p in (0, 1)]
    tree = BVHTree.FromPolygons([tuple(p) for p in pts], skin)
    count = 0
    for a, b in tree.overlap(tree):
        if a < b and not set(skin[a]) & set(skin[b]) and min(np.linalg.norm(pts[list(skin[a])].mean(0) - c) for c in centres) < NEAR_EYE_MM:
            count += 1
    return count


def polyline_gap(points, edges, queries):
    """Largest distance from a query point to the nearest point on `edges` (index pairs into `points`)."""
    a, b = points[edges[:, 0]], points[edges[:, 1]]
    ab = b - a
    worst = 0.0
    for q in queries:
        t = np.clip(((q - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-12), 0, 1)
        worst = max(worst, float(np.linalg.norm(a + ab * t[:, None] - q, axis=1).min()))
    return worst


def blink_gap(obj, rig, turns):
    """Largest distance (mm) between the two lids' margins on the subdivided blinked dog, both eyes, both ways."""
    fr.pose(rig, turns)
    ev = fr.evaluated(obj)
    co = fr.coords(ev)
    edges = np.array([e.vertices[:] for e in ev.edges])
    fr.pose(rig, {})
    worst = 0.0
    for s in ("L", "R"):
        up, lo = (set(eval_group(obj, f"lid.margin.{lid}.{s}")) for lid in ("upper", "lower"))
        for mine, other in ((up, lo), (lo, up)):
            e = edges[np.array([x in other and y in other for x, y in edges])]
            worst = max(worst, polyline_gap(co, e, co[sorted(mine)]))
    return worst


def gaze_axes(rig):
    """{'X': +-1, 'Z': ...}: which of eye.L's X and Z turns is the horizontal one (moves the gaze along world X)
    and the sign that turns the gaze out (toward +X for the left eye)."""
    out = {}
    for axis in ("X", "Z"):
        fr.pose(rig, {"eye.L": (axis, 10)})
        out[axis] = rig.pose.bones["eye.L"].y_axis[0]
    fr.pose(rig, {})
    h = max(out, key=lambda k: abs(out[k]))
    return h, 1 if out[h] > 0 else -1


def render_state(obj, rig, geom, label, turns, outdir, tag, key=0.0):
    """One workbench shot: a close-up along the left eye's rest gaze, in viewport colours."""
    set_keys(obj, key)
    fr.pose(rig, turns)
    cam = bpy.data.objects.get("k9_lid_cam") or bpy.data.objects.new("k9_lid_cam", bpy.data.cameras.new("k9_lid_cam"))
    if cam.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(cam)
    cam.data.lens, cam.data.clip_start, cam.data.clip_end = 50, 1, 2000
    here = Vector(geom["centre"] + geom["gaze"] * 90)
    cam.location = here
    cam.rotation_euler = (Vector(geom["centre"]) - here).to_track_quat("-Z", "Z").to_euler()
    bpy.context.scene.camera = cam
    path = os.path.join(outdir, f"{tag}_{label}.png")
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    fr.pose(rig, {})
    set_keys(obj, 0.0)
    return path


def setup_render():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = 480, 360
    sc.display.shading.light, sc.display.shading.color_type = "STUDIO", "MATERIAL"
    sc.display.shading.show_cavity = False
    sc.world = sc.world or bpy.data.worlds.new("w")
    sc.world.color = (0.9, 0.9, 0.9)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--out", required=True)
    ap.add_argument("--shots", default=None, help="folder for the close-up pngs (lid_sheet.py makes the sheet)")
    ap.add_argument("--tag", default=None)
    ap.add_argument("--ease", type=float, default=None, help="CORNER_EASE for a trial")
    ap.add_argument("--reach", type=float, default=None, help="SKIN_REACH_MM for a trial")
    args = ap.parse_args(argv)
    global SKIN_REACH_MM, CORNER_EASE
    SKIN_REACH_MM = SKIN_REACH_MM if args.reach is None else args.reach
    CORNER_EASE = CORNER_EASE if args.ease is None else args.ease
    obj, rig = bpy.data.objects[f"{args.name}_r2"], bpy.data.objects[f"{args.name}_rig"]
    geom = eye_geometry(obj, "L")
    place_bones(rig, geom)
    geoms = {s: eye_geometry(obj, s) for s in ("L", "R")}
    crease_corners(obj, geoms)
    weight_by_group(obj, geoms)
    if not [m for m in obj.modifiers if m.type == "ARMATURE"]:
        md = obj.modifiers.new("Armature", "ARMATURE")
        md.object = rig
        # Dual quaternion skinning: a vertex at weight 0.5 turns half the angle on its arc. Linear blending pulls it along
        # the chord toward the corner line (candy wrapper) and the half-weight skin then cuts through the lid.
        md.use_deform_preserve_volume = True
    obj.parent = rig
    for m in obj.modifiers:
        if m.type == "MULTIRES":
            m.levels = m.render_levels = m.sculpt_levels = m.total_levels
    # face_rig_v2 reads pieces from `k9_piece`; the r2 mesh has k9_r1_piece (temporary copy, removed before saving)
    values = [d.value for d in obj.data.attributes["k9_r1_piece"].data]
    attr = obj.data.attributes.new("k9_piece", "INT", "FACE")
    attr.data.foreach_set("value", values)
    fr.EYE_R_MM = geom["radius"]
    fr.group = eval_group                                   # set_blink's margin lookup, on the evaluated mesh
    centres = [np.array(rig.data.bones[f"eye.{s}"].head_local) for s in ("L", "R")]

    # rest: the armature at rest moves nothing
    obj.modifiers["Armature"].show_viewport = False
    bare = fr.coords(fr.evaluated(obj))
    obj.modifiers["Armature"].show_viewport = True
    fr.pose(rig, {})
    rest_move = float(np.abs(fr.coords(fr.evaluated(obj)) - bare).max())
    rest_hits = eye_crossings(obj, centres)

    both = lambda k: {**fr.blink_turns("L", k), **fr.blink_turns("R", k)}
    for clear in fr.BLINK_CLEAR_MM + EXTRA_CLEAR_MM:                          # the smallest clearance at which the closed lids do not cross
        spread = fr.set_blink(rig, obj, MEET_BELOW, clear)
        fr.pose(rig, both(1.0))
        hits = eye_crossings(obj, centres)
        fr.pose(rig, {})
        if hits <= rest_hits:
            break
    bones_deg, keyed = tuple(float(d) for d in fr.BLINK_DEG), None
    gap = blink_gap(obj, rig, both(1.0))
    if gap > GATES["blinkGapMm"]:                 # the slit the clearance leaves: close it with the key
        for tight in KEY_CLEAR_MM:
            fr.set_blink(rig, obj, MEET_BELOW, tight)
            margin_deg = tuple(float(d) for d in fr.BLINK_DEG)
            fr.BLINK_DEG = bones_deg
            add_close_keys(obj, rig, bones_deg, margin_deg)
            set_keys(obj, 1.0)
            fr.pose(rig, both(1.0))
            hits_k = eye_crossings(obj, centres)
            fr.pose(rig, {})
            gap_k = blink_gap(obj, rig, both(1.0))
            keyed = {"keyClearMm": tight, "marginDeg": [round(d, 2) for d in margin_deg], "gapMm": round(gap_k, 3), "crossings": hits_k - rest_hits}
            if hits_k <= rest_hits and gap_k <= GATES["blinkGapMm"]:
                gap, hits = gap_k, hits_k
                break
            set_keys(obj, 0.0)
            for kb in [k for k in obj.data.shape_keys.key_blocks if k.name.startswith("expr.blink-close")]:
                obj.shape_key_remove(kb)
        else:
            set_keys(obj, 0.0)
    half_hits = []
    for k in (0.25, 0.5, 0.75):
        set_keys(obj, k)
        fr.pose(rig, both(k))
        half_hits.append(eye_crossings(obj, centres))
    fr.pose(rig, {})
    set_keys(obj, 0.0)
    turn_hits = fr.eye_turn_hits(obj, rig, PIECE_NAMES)
    report = {"k9": "rig-face-head", "breed": args.name, "restMoveMm": round(rest_move, 6), "restCrossingsNearEyes": rest_hits,
              "blinkGapMm": round(gap, 3), "blinkCrossings": hits - rest_hits, "blinkClearMm": clear,
              "partialBlinkCrossings": half_hits, "eyeTurnHits": turn_hits, "eyeTurnDeg": fr.EYE_TURN_DEG,
              "blinkDeg": [round(d, 2) for d in bones_deg], "closeKey": keyed, "lidMarginSpreadDeg": round(spread, 2),
              "eyeRadiusMm": round(geom["radius"], 2), "pivotAheadMm": round(float((geom["pivot"] - geom["centre"]) @ geom["gaze"]), 2)}
    report["pass"] = bool(report["blinkGapMm"] <= GATES["blinkGapMm"] and report["blinkCrossings"] <= GATES["blinkCrossings"]
                          and turn_hits <= GATES["eyeTurnHits"] and rest_move <= GATES["restMoveMm"])
    if args.shots:
        args.shots = os.path.abspath(args.shots)   # a relative render path resolves against the drive root
        os.makedirs(args.shots, exist_ok=True)
        setup_render()
        for o in bpy.data.objects:
            o.hide_render = o not in (obj,)
        axis, sign = gaze_axes(rig)
        tag = args.tag or args.name.lower().replace(" ", "-")
        states = {"open": ({}, 0.0), "half": (both(0.5), 0.5), "closed": (both(1.0), 1.0),
                  "out": ({"eye.L": (axis, sign * fr.EYE_TURN_DEG)}, 0.0), "in": ({"eye.L": (axis, -sign * fr.EYE_TURN_DEG)}, 0.0)}
        report["shots"] = [render_state(obj, rig, geom, k, v[0], args.shots, tag, v[1]) for k, v in states.items()]
    obj.data.attributes.remove(obj.data.attributes["k9_piece"])
    fr.pose(rig, {})
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=args.out, compress=True)
    print("R3A " + json.dumps(report))


if __name__ == "__main__":
    main()
