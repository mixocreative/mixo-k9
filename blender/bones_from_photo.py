"""Place the shared K9 rig's bones from the joints on the side photo, then skin the cage to them (bone heat).

fit_rig_to_cage moved the old body's joints onto the owner's Dachshund and put the elbow at the paw, the knee at the hock
and the neck into the middle of the back (2026-12-17), so the joints come from the photo instead: imagine_topology.py
writes every bone's head and tail in side-photo pixels (images/<id>/imagined/side_bones.json, from the joints the owner
checks on that picture). Photo pixels map onto the cage's side (y forward, z up) by the bounding boxes of the owner's
drawn outlines and the cage; the depth (x) of a side bone is read off the cage around it, a midline bone sits on x = 0,
and every .R bone mirrors its .L.

  blender -b --factory-startup <rigged.blend> --python blender/bones_from_photo.py -- "<Breed>" <side_bones.json> <out.blend>
<rigged.blend> is rig_handwork's output (cage + `<Breed>_rig`). Prints one JSON line.
Rolls are set so X is lateral (a bend about X folds front-to-back).
Trap: bones are unparented-in-place first (use_connect off) so placing a child's head never drags its parent's tail.
"""
import importlib.util
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

_spec = importlib.util.spec_from_file_location("rig_handwork", os.path.join(os.path.dirname(os.path.abspath(__file__)), "rig_handwork.py"))
RIG = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(RIG)

MIDLINE = ("pelvis", "spine", "neck", "head", "snout", "jaw", "tongue", "tail")
OUTERMOST = ("ear", "eye")          # these sit outside the head in a side view: depth from the outermost skin there
EAR_REACH_MM = 60.0                 # weight_ears: a flap vertex lies within this of its ear chain
EAR_SLACK_MM = 10.0                 # weight_ears: how much longer than the flap's own path the tip's surface walk may be
EAR_ROOT_BLEND_MM = 10.0            # weight_ears: the head holds the flap's first this-many mm, fading out
CONNECT_MM = 0.5                    # a bone starting this close to its parent's end is linked to it
FRONT_LEG = ("scapula", "upper_arm", "forearm", "front_pastern", "front_paw")
CHEST_BONE = "spine.04"
LEG_REACH_MM = 30.0                 # a front-leg bone keeps full weight this close to its own segment...
LEG_FADE_MM = 20.0                  # ...fading to none this much further out (the breast sits ~50 mm off the upper arm)
ANAT_WRIST, ANAT_KNEE, ANAT_HOCK = 0.39, 0.64, 0.48  # joint height / elbow or hip height, from the Rigify wolf metarig
# TRAP: the wolf hock (.34) sat 20 mm under the Dachshund heel, where the back of the owner's lower leg stops
# running straight up (64 mm of a 133 mm hip); owner marked it in the demo, 2026-12-17. Hock .48 is the measured one.
SCAPULA_SHARE = 0.35                # share of the upper arm's swing the shoulder blade follows
CROSS_MARGIN_MM = 4.0               # a side bone may weigh this far past the midline (clear_cross_side)
DEPTH_RADIUS_MM = 12.0              # cage vertices within this (in the side plane) of a joint give its depth


def photo_to_cage(bbox_px, cage_co):
    """(px, py) -> (y, z) on the cage: the drawn outlines' box onto the cage's box (the dog faces -y, photo left)."""
    x0, y0, x1, y1 = bbox_px
    ymin, ymax = cage_co[:, 1].min(), cage_co[:, 1].max()
    zmin, zmax = cage_co[:, 2].min(), cage_co[:, 2].max()
    return lambda p: (ymin + (p[0] - x0) / (x1 - x0) * (ymax - ymin), zmax - (p[1] - y0) / (y1 - y0) * (zmax - zmin))


def depth_at(cage_co, y, z, side, outermost):
    """x of a side joint: the mean (or outermost) x of the cage's vertices on that side near (y, z)."""
    near = cage_co[(np.hypot(cage_co[:, 1] - y, cage_co[:, 2] - z) < DEPTH_RADIUS_MM) & (cage_co[:, 0] * side > 0)]
    if len(near) == 0:
        return 0.0
    xs = near[:, 0] * side
    return side * (xs.max() if outermost else xs.mean())


def clear_cross_side(cage, left, margin):
    """Drop a .L bone's weight from vertices more than `margin` mm onto the right side (and .R from the left). Bone heat let
    the left elbow pull 46 belly points on the right side (up to 4.3 mm) and the left ear the top of the head (owner's
    Dachshund, 2026-12-17). Within the margin both sides keep their share, so the midline still blends. Returns how many
    weights were dropped; a vertex left with none is filled by fill_empty afterwards."""
    names = {g.index: g.name for g in cage.vertex_groups}
    dropped = 0
    for v in cage.data.vertices:
        x = v.co.x * left
        for g in [g.group for g in v.groups]:
            n = names[g]
            if (n.endswith(".L") and x < -margin) or (n.endswith(".R") and x > margin):
                cage.vertex_groups[g].remove([v.index])
                dropped += 1
    return dropped


def weight_ears(cage, rig):
    """Skin each ear flap to its ear.01-03 chain by hand; bone heat left part of the owner's hanging flap on the head, so a
    lifted ear tore (2026-12-17). A vertex is on the flap when it lies past the ear root along the chain and the surface
    walk from the ear tip reaches it about as directly as the flap would (d_tip < L - s + r + EAR_SLACK_MM); the cheek
    under a hanging ear is near in space but only reached the long way round through the root. Flap weights blend
    between bone centres along the chain, with the head holding the first EAR_ROOT_BLEND_MM. Ear weight is dropped from
    every other vertex, so a lifted ear does not drag the cheek. Returns {side: flap vertex count}."""
    me = cage.data
    to_cage = cage.matrix_world.inverted() @ rig.matrix_world
    co = np.array([v.co[:] for v in me.vertices])
    vg = {g.name: g for g in cage.vertex_groups}
    head = vg.get("head") or cage.vertex_groups.new(name="head")
    out = {}
    for side in ("L", "R"):
        names = [f"ear.0{k}.{side}" for k in (1, 2, 3)]
        if not all(n in rig.data.bones for n in names):
            continue
        bones = [rig.data.bones[n] for n in names]
        pts = [np.array((to_cage @ b.head_local)[:]) for b in bones] + [np.array((to_cage @ bones[-1].tail_local)[:])]
        seg = [np.linalg.norm(b - a) for a, b in zip(pts, pts[1:])]
        start = np.concatenate([[0.0], np.cumsum(seg)])
        total = start[-1]
        # arc length s along the chain of each vertex's nearest chain point, and its distance r from the chain
        best_r, best_s = np.full(len(co), np.inf), np.zeros(len(co))
        for k, (a, b) in enumerate(zip(pts, pts[1:])):
            d = b - a
            t = np.clip((co - a) @ d / (d @ d), 0, 1)
            r = np.linalg.norm(co - (a + t[:, None] * d), axis=1)
            better = r < best_r
            best_r[better], best_s[better] = r[better], start[k] + t[better] * seg[k]
        tip = int(np.argmin(np.linalg.norm(co - pts[-1], axis=1)))
        d_tip = np.array(RIG.surface_distance(me, [tip]))
        flap = (best_s > 0) & (best_r < EAR_REACH_MM) & (d_tip < total - best_s + best_r + EAR_SLACK_MM)
        groups = {n: vg.get(n) or cage.vertex_groups.new(name=n) for n in names}
        centres = [(start[k] + start[k + 1]) / 2 for k in range(3)]
        for i in range(len(co)):
            v = me.vertices[i]
            if not flap[i]:
                for n in names:
                    if any(g.group == groups[n].index for g in v.groups):
                        groups[n].remove([i])
                continue
            for g in [g.group for g in v.groups]:
                cage.vertex_groups[g].remove([i])
            sv = best_s[i]
            k = int(np.clip(np.searchsorted(centres, sv) - 1, 0, 1))
            f = float(np.clip((sv - centres[k]) / (centres[k + 1] - centres[k]), 0, 1))
            h = float(np.clip(1 - sv / EAR_ROOT_BLEND_MM, 0, 1))
            if h > 0:
                head.add([i], h, "REPLACE")
            for n, w in ((names[k], (1 - f) * (1 - h)), (names[k + 1], f * (1 - h))):
                if w > 0:
                    groups[n].add([i], w, "REPLACE")
        out[side] = int(flap.sum())
    return out


def owner_bones(path, breed):
    """{bone: (head, tail, roll)} in armature space from the owner's hand-edited rig (RIGGED_<breed>_rig or RIGGED_rig, the owner renamed it 2026-12-17; else
    <breed>_rig) in a saved .blend. TRAP: the owner edits bones in K9_RIGGED; re-placing them from the photo threw
    their work away ('i edeite bone position too why u redo them', 2026-12-17)."""
    with bpy.data.libraries.load(path) as (f, t):
        name = next(n for n in (f"RIGGED_{breed}_rig", "RIGGED_rig", f"{breed}_rig") if n in f.objects)
        t.objects = [name]
    arm = t.objects[0]
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    out = {b.name: (b.head.copy(), b.tail.copy(), b.roll) for b in arm.data.edit_bones}
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.data.objects.remove(arm)
    return out


def keep_legs_off_chest(cage, rig):
    """Front-leg bones hold only points within LEG_REACH_MM (+ LEG_FADE_MM) of their own segment; the share they lose
    goes to the chest bone. TRAP: bone heat gave the breast between the front legs ~0.2 of upper_arm, so lifting a leg
    dragged it 145 mm (owner, 2026-12-17: 'breast wrongly moved with front leg'). Returns points changed."""
    vg = {g.name: g for g in cage.vertex_groups}
    chest = vg.get(CHEST_BONE) or cage.vertex_groups.new(name=CHEST_BONE)
    to_rig = rig.matrix_world.inverted() @ cage.matrix_world
    co = np.array([(to_rig @ v.co)[:] for v in cage.data.vertices])
    changed = set()
    for side in ("L", "R"):
        for n in FRONT_LEG:
            g = vg.get(f"{n}.{side}")
            if g is None:
                continue
            b = rig.data.bones[g.name]
            a, t = np.array(b.head_local), np.array(b.tail_local)
            u = np.clip(((co - a) @ (t - a)) / ((t - a) @ (t - a)), 0, 1)
            dist = np.linalg.norm(co - (a + u[:, None] * (t - a)), axis=1)
            keep = np.clip(1 - (dist - LEG_REACH_MM) / LEG_FADE_MM, 0, 1)
            for i in np.nonzero(keep < 1)[0]:
                try:
                    w = g.weight(int(i))
                except RuntimeError:
                    continue
                lost = w * (1 - keep[i])
                if keep[i] > 0:
                    g.add([int(i)], w * keep[i], "REPLACE")
                else:
                    g.remove([int(i)])
                chest.add([int(i)], lost, "ADD")
                changed.add(int(i))
    return len(changed)


def leg_section(cage_co, side, z, ylo, yhi):
    """Front and back (y) of one leg's skin in a 6 mm slice at height z, between ylo and yhi."""
    k = np.sort(cage_co[(cage_co[:, 0] * side > 8) & (np.abs(cage_co[:, 2] - z) < 3) & (cage_co[:, 1] > ylo) & (cage_co[:, 1] < yhi)][:, 1])
    # TRAP: the slice can catch another part (a tail point at y 262 behind the Dachshund's hock pushed the hock 20 mm
    # out of the leg); keep the biggest run of points with no gap over 20 mm, which is the leg itself
    runs = np.split(k, np.where(np.diff(k) > 20)[0] + 1)
    k = max(runs, key=len)
    return k.min(), k.max()


def apply_anatomy(eb, cage_co, to_rig, left):
    """Real-dog joint heights and the helper bones of Blender's Rigify wolf metarig (the industry quadruped base).
    Wrist .39 of elbow height, stifle .64 and hock .34 of hip height (wolf proportions), each placed inside the leg's
    own skin; breast.<s> (child of the chest) and haunch.<s> (child of the pelvis) keep the chest and rump in shape
    when the legs swing. TRAP: the owner's wrist sat at .72 of elbow height, so the pastern outgrew the forearm and
    poses bent in the wrong place (owner: 'make it more akin to dog real bone structure', 2026-12-17).
    Works in cage space (rig shares it here: to_rig is identity up to the owner's offset)."""
    inv = to_rig.inverted()
    for s, side in (("L", left), ("R", -left)):
        sh, el = inv @ eb[f"upper_arm.{s}"].head, inv @ eb[f"forearm.{s}"].head
        hip = inv @ eb[f"thigh.{s}"].head
        joints = {}
        wz = ANAT_WRIST * el.z
        f, b = leg_section(cage_co, side, wz, el.y - 80, el.y + 40)
        joints[("forearm", "front_pastern")] = Vector(((inv @ eb[f"front_pastern.{s}"].head).x, (f + b) / 2, wz))
        kz, hz = ANAT_KNEE * hip.z, ANAT_HOCK * hip.z
        f, b = leg_section(cage_co, side, kz, hip.y - 60, hip.y + 120)
        joints[("thigh", "shin")] = Vector(((inv @ eb[f"shin.{s}"].head).x, f + 0.3 * (b - f), kz))
        f, b = leg_section(cage_co, side, hz, hip.y, hip.y + 140)
        joints[("shin", "hind_pastern")] = Vector(((inv @ eb[f"hind_pastern.{s}"].head).x, b - 0.3 * (b - f), hz))
        for (up, down), p in joints.items():
            q = to_rig @ p
            eb[f"{up}.{s}"].tail = q
            eb[f"{down}.{s}"].head = q
        front = cage_co[(cage_co[:, 2] > el.z) & (cage_co[:, 2] < sh.z) & (np.abs(cage_co[:, 0]) < 10)][:, 1].min()
        helpers = {
            f"breast.{s}": ("spine.04", Vector((0.25 * sh.x, sh.y + 0.3 * (el.y - sh.y), sh.z - 0.08 * (sh.z - el.z))),
                            Vector((0.25 * sh.x, front + 15.0, sh.z - 0.64 * (sh.z - el.z)))),
            f"haunch.{s}": ("pelvis", Vector((0.0, hip.y + 0.1 * hip.z, 0.8 * hip.z)), Vector((0.67 * hip.x, hip.y - 0.15 * hip.z, 1.15 * hip.z))),
        }
        for name, (parent, head, tail) in helpers.items():
            b = eb.get(name) or eb.new(name)
            b.head, b.tail, b.parent, b.use_deform = to_rig @ head, to_rig @ tail, eb[parent], True
    # tail_root: a twin of tail.01 that turns half as far (set per pose by export_pose_demo, per frame by the demo
    # page). The skin between rump and tail rides it, so the root bends in two half steps instead of pinching
    # (owner: 'tail still tear apart', 2026-12-17). Named without 'tail.' so the tail-chain code never counts it.
    t1 = eb["tail.01"]
    tr = eb.get("tail_root") or eb.new("tail_root")
    tr.head, tr.tail, tr.roll, tr.parent, tr.use_deform = t1.head, t1.tail, t1.roll, t1.parent, True


def add_auto_scapula(rig, share=None):
    """Each shoulder blade turns by SCAPULA_SHARE of its upper arm's swing (a driver, as in studio auto-scapula rigs:
    a dog's scapula is held by muscle only and slides with the leg; left still, a big swing creased the shoulder).
    A driver reads the arm's local rotation, so no dependency loop with the child bone. Blender-side only: the app's
    leg drag does not read drivers (debt: give its solver the same share)."""
    share = SCAPULA_SHARE if share is None else share
    for s in ("L", "R"):
        pb = rig.pose.bones.get(f"scapula.{s}")
        if pb is None:
            continue
        pb.rotation_mode = "XYZ"
        pb.driver_remove("rotation_euler", 0)
        d = pb.driver_add("rotation_euler", 0).driver
        d.type = "SCRIPTED"
        v = d.variables.new()
        v.name, v.type = "arm", "TRANSFORMS"
        t = v.targets[0]
        t.id, t.bone_target = rig, f"upper_arm.{s}"
        t.transform_type, t.transform_space, t.rotation_mode = "ROT_X", "LOCAL_SPACE", "AUTO"
        d.expression = f"arm * {share}"


def main():
    breed, bones_json, out = sys.argv[sys.argv.index("--") + 1:][:3]
    rig = bpy.data.objects[f"{breed}_rig"]
    cage = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("_cage"))
    owner = owner_bones(bones_json, breed) if bones_json.endswith(".blend") else None
    px = {} if owner else json.load(open(bones_json))
    to_rig = rig.matrix_world.inverted() @ cage.matrix_world
    cage_co = np.array([v.co[:] for v in cage.data.vertices])
    to_yz = photo_to_cage(px["_bbox"], cage_co) if px else None
    left = 1.0 if (rig.matrix_world @ rig.data.bones["upper_arm.L"].head_local).x > 0 else -1.0

    def place(p, name, side):
        y, z = to_yz(p)
        mid = name.startswith(MIDLINE) and not name.startswith(OUTERMOST)
        x = 0.0 if mid else depth_at(cage_co, y, z, side, name.startswith(OUTERMOST))
        return to_rig @ Vector((x, y, z))

    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = rig.data.edit_bones
    for b in eb:
        b.use_connect = False
    placed = []
    for name, ends in px.items():
        if name.startswith("_"):
            continue
        for bname, side in ((name, left), (name.replace(".L", ".R"), -left)) if name.endswith(".L") else ((name, left),):
            if bname in eb:
                eb[bname].head, eb[bname].tail = place(ends[0], bname, side), place(ends[1], bname, side)
                placed.append(bname)
    if owner:  # the owner placed the bones by hand: take them exactly, rolls included; only the weights are redone
        for b in eb:
            if b.name in owner:
                b.head, b.tail, b.roll = owner[b.name]
                placed.append(b.name)
    if "--anatomy" in sys.argv:
        apply_anatomy(eb, cage_co, to_rig, left)
        placed += [b.name for b in eb if b.name.startswith(("breast.", "haunch.", "tail_root"))]
    # eye and lid bones stay put: add_eyeballs.py finds the owner's carved eye slit from the cage and moves them there
    # (the photo map put the eye 9 mm off, and the slit search then took a 48 mm crease for the eye)
    placed += [b.name for b in eb if b.name.startswith(("eye.", "eyelid."))]
    if not owner and "root" in eb and "pelvis" in eb:  # the ground under the pelvis
        p = eb["pelvis"].head.copy()
        floor = (to_rig @ Vector((0, 0, cage_co[:, 2].min()))).z
        eb["root"].head, eb["root"].tail = Vector((p.x, p.y, floor)), Vector((p.x, p.y - 40.0, floor))
        placed.append("root")
    # roll: every bone's X axis lateral, so a rotation about X folds it front-to-back (the fit's old rolls swung a bent
    # elbow's paw 52 mm sideways). Z faces up on a lying bone, forward (-y) on a standing one.
    up, fwd = to_rig.to_3x3() @ Vector((0, 0, 1)), to_rig.to_3x3() @ Vector((0, -1, 0))
    for b in ([] if owner else eb):
        b.align_roll(fwd if abs(b.vector.normalized().dot(up.normalized())) > 0.7 else up)
    # link every bone that starts where its parent ends (the owner: 'bones start and ends that meets to linked'); placing
    # needed use_connect off, and left off the chains showed as loose bones. Branches (jaw, eyes, ears, scapulae, thighs)
    # start part-way along their parent and stay unlinked.
    for b in eb:
        if b.parent and (b.head - b.parent.tail).length < CONNECT_MM:
            b.use_connect = True
    bpy.ops.object.mode_set(mode="OBJECT")
    missing = [b.name for b in rig.data.bones if b.name not in placed]
    cage.vertex_groups.clear()
    RIG.heat_weights(cage, rig)
    cross = clear_cross_side(cage, left, CROSS_MARGIN_MM)
    ears = weight_ears(cage, rig)
    chest = keep_legs_off_chest(cage, rig)
    RIG.fill_empty(cage)
    add_auto_scapula(rig)
    RIG.tag_pieces(cage)
    unweighted = sum(1 for v in cage.data.vertices if not any(e.weight > 1e-4 for e in v.groups))
    assert unweighted == 0, f"{unweighted} cage vertices have no bone weight"
    bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
    print("BONES_FROM_PHOTO " + json.dumps({"breed": breed, "out": out, "placed": len(placed), "not_placed": missing,
                                            "groups": len(cage.vertex_groups), "cross_side_dropped": cross, "ear_flap_verts": ears, "leg_off_chest": chest}))


if __name__ == "__main__":
    main()
