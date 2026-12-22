"""Animator controls for a dog rig in the studio quadruped layout (Rigify's paw): per leg a foot control, a heel
control hanging from it, and a pole that aims the elbow or knee. A 2-bone IK (upper arm + forearm, thigh + shin)
reaches the heel, the pastern points at the paw, the paw copies the foot control's turn. Moving the foot carries the
whole leg; moving the heel bends the wrist or hock. Controls are non-deform bones named ctrl_*; deform bones and
weights are untouched. Every pose action gets the controls keyed where its own legs already are, so turning the IK
on changes no pose.

    blender -b <poses.blend> --python blender/ik_controls.py -- <rig object> <action prefix> <out.blend>
    live:   sys.path.insert(0, r"S:/ai/k9/blender"); import ik_controls; ik_controls.install(rig, "POSES_pose_")

A tail-tip control (ctrl_tail, child of the pelvis) drives a 5-bone IK on the tail.
Owner, 2026-12-17: 'make all possible thing use ik according to industry standard'. Spine, neck, head and ears
stay FK, as in studio quadruped rigs: they are posed by turning, not by reaching for a point.
TRAP: a 3-bone IK (to the paw) cannot hold a pose: with the foot fixed it shares the bend between knee and hock as
it likes, and beg/scratch came back 80 deg off. Two bones with a pole have one answer, so every pose snaps exactly.
"""
import math
import sys

import re

import bpy
from mathutils import Vector

# leg kind: (pastern bone, paw bone, mid bone whose head is the elbow/knee, which way that joint points)
LEGS = {"front": ("front_pastern", "front_paw", "forearm", Vector((0, 1, 0))),   # dog elbow points back
        "hind": ("hind_pastern", "hind_paw", "shin", Vector((0, -1, 0)))}        # dog knee (stifle) points forward
POLE_MM = 120.0      # pole distance from its joint
def tail_bones(rig):
    """tail.01 .. tail.NN in chain order; five on the master rig, nine after tail_split.py. IK reaches the last one's
    tail; tail_root follows tail.01 (FOLLOW)."""
    return sorted(b.name for b in rig.data.bones if re.match(r"tail\.\d\d$", b.name))
CONTROLS = "ctrl_"


def control_names():
    return [f"{CONTROLS}{k}_{part}.{s}" for k in LEGS for s in "LR" for part in ("paw", "heel", "pole")] + [f"{CONTROLS}tail"]


def pole_direction(joint, start, end, fallback):
    """Which way the joint sticks out of the line from the upper bone's head to the heel: the plane the leg bends in.
    Used for the rest pole only; snap_actions searches each pose's pole (place_pole)."""
    line = end - start
    off = joint - (start + line * ((joint - start).dot(line) / line.length_squared))
    return off.normalized() if off.length > 5 else fallback


def add_bones(rig):
    """Creates the control bones in edit mode. Feet and poles hang from root (a planted foot stays put when the body
    moves); each heel hangs from its foot."""
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = rig.data.edit_bones
    for kind, (pastern, paw, mid, out) in LEGS.items():
        for s in "LR":
            p, m, pa = eb[f"{paw}.{s}"], eb[f"{mid}.{s}"], eb[f"{pastern}.{s}"]
            foot = eb.get(f"{CONTROLS}{kind}_paw.{s}") or eb.new(f"{CONTROLS}{kind}_paw.{s}")
            foot.head, foot.tail, foot.roll, foot.parent, foot.use_deform = p.head, p.tail, p.roll, eb["root"], False
            heel = eb.get(f"{CONTROLS}{kind}_heel.{s}") or eb.new(f"{CONTROLS}{kind}_heel.{s}")
            heel.head, heel.tail, heel.roll, heel.parent, heel.use_deform = pa.head, pa.tail, pa.roll, foot, False
            pole = eb.get(f"{CONTROLS}{kind}_pole.{s}") or eb.new(f"{CONTROLS}{kind}_pole.{s}")
            pole.head = m.head + pole_direction(m.head, m.parent.head, m.tail, out) * POLE_MM
            pole.tail = pole.head + Vector((0, 0, 20))
            pole.parent, pole.use_deform = eb["root"], False
    last = eb[tail_bones(rig)[-1]]
    t = eb.get(f"{CONTROLS}tail") or eb.new(f"{CONTROLS}tail")
    t.head, t.tail = last.tail, last.tail + (last.tail - last.head).normalized() * 20
    t.parent, t.use_deform = eb["pelvis"], False   # the tail tip travels with the rump
    bpy.ops.object.mode_set(mode="POSE")
    for n in control_names():
        rig.pose.bones[n].rotation_mode = "QUATERNION"


def turn_between(a, b):
    """Angle in radians between two rotations, 0..pi. TRAP: Blender's quaternion difference reads 0..2pi (q and -q are
    one turn), so an unfolded search scores a perfect match as 360 deg off and picks the knee bent backwards."""
    return math.pi - abs(math.pi - a.rotation_difference(b).angle)


def best_pole_angle(rig, con, chain):
    """The pole angle that leaves the chain as it is at rest (searched: the closed form depends on bone rolls)."""
    rest = {n: rig.data.bones[n].matrix_local.to_quaternion() for n in chain}
    def error(deg):
        con.pole_angle = math.radians(deg)
        bpy.context.view_layer.update()
        return sum(turn_between(rig.pose.bones[n].matrix.to_quaternion(), rest[n]) for n in chain)
    best = min(range(-180, 180, 5), key=error)
    best = min((best + d / 4 for d in range(-20, 21)), key=error)
    error(best)
    return best


def add_constraints(rig):
    """Per leg: 2-bone IK on the mid bone to the heel (pole), pastern tracks the paw control, paw copies its turn.
    The pole angles are searched at rest, so the rig is put to rest first (no action, no turns)."""
    if rig.animation_data:
        rig.animation_data.action = None
    for pb in rig.pose.bones:
        pb.location, pb.rotation_quaternion, pb.rotation_euler, pb.scale = (0, 0, 0), (1, 0, 0, 0), (0, 0, 0), (1, 1, 1)
    for kind, (pastern, paw, mid, _) in LEGS.items():
        for s in "LR":
            pb = rig.pose.bones[f"{mid}.{s}"]
            ik = pb.constraints.get("IK") or pb.constraints.new("IK")
            ik.target, ik.subtarget = rig, f"{CONTROLS}{kind}_heel.{s}"
            ik.pole_target, ik.pole_subtarget = rig, f"{CONTROLS}{kind}_pole.{s}"
            ik.chain_count, ik.use_stretch = 2, False
            best_pole_angle(rig, ik, [pb.name, pb.parent.name])
            pp = rig.pose.bones[f"{pastern}.{s}"]
            track = pp.constraints.get("to paw") or pp.constraints.new("DAMPED_TRACK")
            track.name, track.target, track.subtarget, track.track_axis = "to paw", rig, f"{CONTROLS}{kind}_paw.{s}", "TRACK_Y"
            pw = rig.pose.bones[f"{paw}.{s}"]
            rot = pw.constraints.get("foot") or pw.constraints.new("COPY_ROTATION")
            rot.name, rot.target, rot.subtarget = "foot", rig, f"{CONTROLS}{kind}_paw.{s}"
    # tail: no pole (a many-bone chain has many answers). The solver starts from the keyed FK turns, so a tip control
    # keyed where the pose's tip already is changes nothing, and dragging it bends the tail from there.
    pb = rig.pose.bones[tail_bones(rig)[-1]]
    ik = pb.constraints.get("IK") or pb.constraints.new("IK")
    ik.target, ik.subtarget, ik.chain_count, ik.use_stretch = rig, f"{CONTROLS}tail", len(tail_bones(rig)), False


def our_constraints(rig):
    names = [f"{LEGS[k][i]}.{s}" for k in LEGS for s in "LR" for i in (0, 1, 2)] + [tail_bones(rig)[-1]]
    return [c for n in names for c in rig.pose.bones[n].constraints if c.name in ("IK", "to paw", "foot")]


def snap_actions(rig, prefix):
    """Keys the controls in every action named prefix* where that pose's own paws, heels and knees are, read with
    the IK off. Returns {action: worst bone turn change in degrees with the IK back on} (0 = the pose kept)."""
    cons = our_constraints(rig)
    deform = [pb.name for pb in rig.pose.bones if rig.data.bones[pb.name].use_deform]
    report = {}
    for act in [a for a in bpy.data.actions if a.name.startswith(prefix)]:
        rig.animation_data_create().action = act
        if act.slots:
            rig.animation_data.action_slot = act.slots[0]
        for c in cons:
            c.enabled = False
        bpy.context.scene.frame_set(1)
        bpy.context.view_layer.update()
        before = {n: rig.pose.bones[n].matrix.to_quaternion() for n in deform}
        legs = []
        for kind, (pastern, paw, mid, _) in LEGS.items():
            for s in "LR":
                m = rig.pose.bones[f"{mid}.{s}"]
                legs.append((f"{CONTROLS}{kind}_pole.{s}", [m.name, m.parent.name], m.parent.head.copy(), m.head.copy(), m.tail.copy()))
                for name, src in ((f"{CONTROLS}{kind}_paw.{s}", paw), (f"{CONTROLS}{kind}_heel.{s}", pastern)):
                    key_matrix(rig, name, rig.pose.bones[f"{src}.{s}"].matrix.copy())   # foot first: the heel is its child
        tip = rig.pose.bones[f"{CONTROLS}tail"].matrix.copy()
        tip.translation = rig.pose.bones[tail_bones(rig)[-1]].tail
        key_matrix(rig, f"{CONTROLS}tail", tip)
        for c in cons:
            c.enabled = True
        for pole, chain, hip, knee, heel in legs:
            place_pole(rig, pole, chain, before, hip, knee, heel)
        bpy.context.view_layer.update()
        drift = {n: math.degrees(turn_between(before[n], rig.pose.bones[n].matrix.to_quaternion())) for n in deform}
        worst = max(drift, key=drift.get)
        report[act.name] = (round(drift[worst], 1), worst)
    return report


def key_matrix(rig, name, matrix):
    pb = rig.pose.bones[name]
    pb.matrix = matrix
    bpy.context.view_layer.update()
    pb.keyframe_insert("location", frame=1)
    pb.keyframe_insert("rotation_quaternion", frame=1)


def place_pole(rig, pole, chain, want, hip, knee, heel):
    """Keys the pole where the IK rebuilds this pose's upper leg best: swung round the hip-heel line in 5 deg steps,
    then 1 deg. TRAP: a fixed rule (pole out along the bend) flipped deep folds like sit by 100 deg, because the
    upper bone's own twist differs from rest and the hip and hock nearly meet; searching needs no rule.
    TRAP: the circle is round the leg's axis, not the knee. Round the knee, a long leg's fold (knee further than POLE_MM
    off the axis) left whole pole angles out of reach and a Great Dane's sit came back 70 deg off."""
    axis = (heel - hip).normalized()
    centre = hip + axis * (knee - hip).dot(axis)
    u = knee - centre
    u = (u - axis * u.dot(axis)).normalized() if u.length > 1e-3 else axis.orthogonal().normalized()
    v, radius = axis.cross(u), (knee - centre).length + POLE_MM
    def error(deg):
        a = math.radians(deg)
        m = rig.pose.bones[pole].matrix.copy()
        m.translation = centre + (u * math.cos(a) + v * math.sin(a)) * radius
        rig.pose.bones[pole].matrix = m
        bpy.context.view_layer.update()
        return sum(turn_between(want[n], rig.pose.bones[n].matrix.to_quaternion()) for n in chain)
    best = min(range(-180, 180, 5), key=error)
    best = min(range(best - 5, best + 6), key=error)
    error(best)
    rig.pose.bones[pole].keyframe_insert("location", frame=1)


LEG_BONES = ("upper_arm", "forearm", "front_pastern", "front_paw", "thigh", "shin", "hind_pastern", "hind_paw")
GROUPS = (("Controls", True), ("Body (turn these)", True), ("Leg bones (moved by IK)", False), ("Helpers (automatic)", False))


def bone_group(name):
    if name.startswith(CONTROLS):
        return "Controls"
    if name.startswith("MCH-") or name.split(".")[0] in ("breast", "haunch") or name == "tail_root":
        return "Helpers (automatic)"
    return "Leg bones (moved by IK)" if name.split(".")[0] in LEG_BONES else "Body (turn these)"


def tidy(rig):
    """Studio layout for the bone display: four bone collections (the IK-driven leg bones and the automatic helpers
    hidden), and every control drawn as its own ring or diamond (WGT-* objects in an excluded K9_WIDGETS collection).
    Owner, 2026-12-17: a control drawn on top of its bone could not be selected, and MCH-breast on breast looked
    like a second pair of breast bones."""
    arm = rig.data
    cols = {}
    for name, visible in GROUPS:
        cols[name] = arm.collections.get(name) or arm.collections.new(name)
        cols[name].is_visible = visible
    for b in arm.bones:
        for c in list(b.collections):
            c.unassign(b)
        cols[bone_group(b.name)].assign(b)
        b.hide = False
    for c in [c for c in arm.collections_all if c.name not in cols]:
        arm.collections.remove(c)
    wcol = bpy.data.collections.get("K9_WIDGETS") or bpy.data.collections.new("K9_WIDGETS")
    if wcol.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(wcol)
    bpy.context.view_layer.layer_collection.children[wcol.name].exclude = True

    def widget(name, verts, edges):
        me = bpy.data.meshes.get(name) or bpy.data.meshes.new(name)
        me.clear_geometry()
        me.from_pydata(verts, edges, [])
        ob = bpy.data.objects.get(name) or bpy.data.objects.new(name, me)
        if ob.name not in wcol.objects:
            wcol.objects.link(ob)
        return ob

    def ring(name, r, n=24):   # round the bone's own axis (bone Y), radius in mm
        return widget(name, [(r * math.cos(2 * math.pi * i / n), 0, r * math.sin(2 * math.pi * i / n)) for i in range(n)],
                      [(i, (i + 1) % n) for i in range(n)])
    d = 8
    shapes = {"paw": ring("WGT-paw", 24), "heel": ring("WGT-heel", 14), "tail": ring("WGT-tail", 12),
              "pole": widget("WGT-pole", [(d, 0, 0), (-d, 0, 0), (0, d, 0), (0, -d, 0), (0, 0, d), (0, 0, -d)],
                             [(0, 2), (2, 1), (1, 3), (3, 0), (0, 4), (4, 1), (1, 5), (5, 0), (2, 4), (4, 3), (3, 5), (5, 2)])}
    for pb in rig.pose.bones:
        if pb.name.startswith(CONTROLS):
            pb.custom_shape = shapes["tail" if pb.name == f"{CONTROLS}tail" else pb.name.split("_")[2].split(".")[0]]
            pb.use_custom_shape_bone_size = False   # widget sizes are in mm, not bone lengths


def install(rig, prefix):
    """Adds the bones and constraints and snaps every pose action. Side effects: edits the rig and the actions."""
    add_bones(rig)
    add_constraints(rig)
    report = snap_actions(rig, prefix)
    tidy(rig)
    return report


if __name__ == "__main__":
    rig_name, prefix, out = sys.argv[sys.argv.index("--") + 1:][:3]
    print("IK_CONTROLS", install(bpy.data.objects[rig_name], prefix))
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
