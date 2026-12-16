"""Exports a rigged hand-cage dog as one GLB with a clip per test pose and face, for tools/pose-demo (the owner clicks
through them to spot bad deformation). Run on a finished build (mouth_parts output):

    blender -b --factory-startup <dog_mouth.blend> --python blender/export_pose_demo.py -- <Breed> <out.glb>

Poses are written the way an animator thinks of them: the hips' drop and tilt, paws planted at targets (solved by
temporary IK, then frozen into plain bone rotations so the GLB needs no constraints), and FK turns for the rest.
Faces only key face bones, so the page plays a pose and a face together. TRAP: a clip keys only its own bones; the
page must return the skeleton to rest before applying one, or the last pose's leftovers stay.
Signs (this rig, bone-local X lateral): pelvis -X lifts the front (about the shoulders: drops the rump); jaw -X opens; ear.01.L (-10, 0, +43) lifts.
"""
import math
import sys

import bpy
from mathutils import Euler, Matrix, Vector

FRONT = ("front_pastern", 3)   # IK bone and chain length: pastern, forearm, upper arm
HIND = ("hind_pastern", 3)     # pastern, shin, thigh

# name: {"hips": (drop_mm, tilt_deg[, pivot]), "paws": {"front.L": (dy, dz) from rest}, "fk": {bone: (x, y, z) deg}}
# Tight folds (sit, lie, scratch) are FK: a 3-bone IK flips the hock up when the leg must fold hard.
# Paw offsets are along the body (y, - = forward) and up (z); a planted paw is dz 0. The tilt turns the body about
# `pivot`: "shoulder" keeps the chest where it stands (sit: the rump goes down), "hip" keeps the rump (beg), and the
# drop then lowers that point.
POSES = {
    "stand": {},
    "walk": {"paws": {"front.L": (-45, 30), "hind.R": (35, 25)}, "fk": {"tail.01": (0, 0, 15), "head": (8, 0, 0)}},
    "trot": {"paws": {"front.L": (-60, 45), "hind.R": (-40, 35), "front.R": (25, 0), "hind.L": (30, 0)}},
    "give_paw": {"paws": {"front.L": (-90, 95)}, "fk": {"head": (0, 18, 0)}},
    "sit": {"hips": (-15, -24, "shoulder"), "paws": {"front.L": (0, 0), "front.R": (0, 0)}, "fk": {"neck.01": (12, 0, 0)},
            "aim": {"tail.01": (200,), "tail.02": (185,), "tail.03": (180,), "tail.04": (180,), "tail.05": (180,), "thigh.L": (-15,), "shin.L": (190,), "hind_pastern.L": (0,), "hind_paw.L": (0,), "thigh.R": (-15,), "shin.R": (190,), "hind_pastern.R": (0,), "hind_paw.R": (0,)}},
    "lie_down": {"hips": (68, 0), "paws": {"front.L": (-95, 0), "front.R": (-95, 0)},
                 "aim": {"thigh.L": (-35,), "shin.L": (205,), "hind_pastern.L": (0,), "hind_paw.L": (0,), "thigh.R": (-35,), "shin.R": (205,), "hind_pastern.R": (0,), "hind_paw.R": (0,)}},
    "play_bow": {"hips": (0, 14, "hip"), "paws": {"front.L": (-80, 0), "front.R": (-80, 0)}, "fk": {"tail.01": (-25, 0, 0)}},
    "beg": {"hips": (80, -65, "hip"), "fk": {"neck.01": (30, 0, 0), "head": (15, 0, 0)},
            "aim": {"tail.01": (200,), "tail.02": (185,), "tail.03": (180,), "tail.04": (180,), "tail.05": (180,), "thigh.L": (-15,), "shin.L": (190,), "hind_pastern.L": (0,), "hind_paw.L": (0,), "thigh.R": (-15,), "shin.R": (190,), "hind_pastern.R": (0,), "hind_paw.R": (0,), "upper_arm.L": (-15, -0.5), "forearm.L": (-80, -0.2), "front_pastern.L": (-55,), "front_paw.L": (-55,), "upper_arm.R": (-15, -0.5), "forearm.R": (-80, -0.2), "front_pastern.R": (-55,), "front_paw.R": (-55,)}},
    "look_back": {"fk": {"spine.03": (0, 0, 12), "spine.04": (0, 0, 15), "neck.01": (0, 0, 30), "neck.02": (0, 0, 25)}},
    "scratch": {"hips": (-15, -24, "shoulder"), "paws": {"front.L": (0, 0), "front.R": (0, 0)}, "fk": {"neck.01": (0, 0, 20), "head": (0, 20, 0)},
                "aim": {"tail.01": (200,), "tail.02": (185,), "tail.03": (180,), "tail.04": (180,), "tail.05": (180,), "thigh.R": (-15,), "shin.R": (190,), "hind_pastern.R": (0,), "hind_paw.R": (0,), "thigh.L": (20,), "shin.L": (45,), "hind_pastern.L": (70,), "hind_paw.L": (70,)}},
}
FACES = {
    "neutral": {},
    "mouth_open": {"jaw": (-25, 0, 0)},
    "pant": {"jaw": (-30, 0, 0), "tongue.03": (-6, 0, 0), "tongue.04": (-12, 0, 0)},   # more bend sank the tongue into the jaw
    "alert_ears": {"ear.01.L": (-10, 0, 43), "ear.01.R": (-10, 0, -43), "ear.02.L": (0, 0, -20), "ear.02.R": (0, 0, 20)},
    "one_ear_up": {"ear.01.L": (-10, 0, 55), "ear.02.L": (0, 0, -25)},   # ear.02 Z+85 twisted the flap at its root
    "head_tilt": {"head": (0, 25, 0), "ear.01.R": (0, 0, -15), "ear.01.L": (0, 0, 18)},   # L ear swings out of the neck
    "look_left": {"eye.L": (0, 0, 20), "eye.R": (0, 0, 20)},
    "look_right": {"eye.L": (0, 0, -20), "eye.R": (0, 0, -20)},
}

SCAPULA_SHARE = 0.35   # same share as bones_from_photo's auto-scapula driver


def to_rest(rig):
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.location, pb.rotation_quaternion, pb.scale = (0, 0, 0), (1, 0, 0, 0), (1, 1, 1)
    bpy.context.view_layer.update()


def apply_fk(rig, fk):
    for name, deg in fk.items():
        pb = rig.pose.bones.get(name)
        if pb:
            pb.rotation_quaternion = Euler([math.radians(a) for a in deg], "XYZ").to_quaternion()


def apply_aim(rig, aims):
    """Points each named bone along a side-view direction: angle in degrees from forward-horizontal (0 forward,
    90 up, 180 back, -90 down), optional splay as the sideways share. Parents first, so a child aims from where its
    parent left it. Hand-set joint angles left the dachshund's short hind feet floating or crushed under the thigh
    (owner screenshots, 2026-12-17); a sitting dog is easier to describe as directions: thigh forward, shin back,
    hock and paw flat on the ground."""
    for name in sorted(aims, key=lambda n: len(rig.pose.bones[n].parent_recursive)):
        pb = rig.pose.bones[name]
        a, *splay = aims[name]
        side = 1 if name.endswith(".L") else -1
        d = Vector(((splay[0] if splay else 0) * side, -math.cos(math.radians(a)), math.sin(math.radians(a)))).normalized()
        m = pb.matrix.copy()
        q = (m.to_3x3() @ Vector((0, 1, 0))).rotation_difference(d)
        r = q.to_matrix().to_4x4() @ m.to_3x3().to_4x4()
        r.translation = m.translation
        pb.matrix = r
        bpy.context.view_layer.update()


def add_scapula_share(rig, frozen):
    """Bakes the auto-scapula (SCAPULA_SHARE of the upper arm's swing) into the frozen pose: drivers do not travel in a
    GLB, and without it a lifted foreleg came out from under the chest (owner screenshot, give paw)."""
    for side in ("L", "R"):
        sc, ua = rig.pose.bones[f"scapula.{side}"], rig.pose.bones[f"upper_arm.{side}"]
        rest_local = ua.bone.parent.matrix_local.inverted() @ ua.bone.matrix_local
        local = (frozen[sc.name] @ rest_local).inverted() @ frozen[ua.name]
        angle = local.to_euler("XYZ").x * SCAPULA_SHARE
        m = frozen[sc.name]
        head = m.translation.copy()
        delta = Matrix.Translation(head) @ Matrix.Rotation(angle, 4, m.to_3x3().col[0].normalized()) @ Matrix.Translation(-head)
        for b in [sc] + list(sc.children_recursive):
            frozen[b.name] = delta @ frozen[b.name]


def pose_frozen(rig, spec):
    """Sets one pose and returns {bone: matrix} with every constraint's effect included."""
    to_rest(rig)
    drop, tilt, *pivot = spec.get("hips", (0, 0))
    pv = rig.pose.bones["pelvis"]
    anchor = {"shoulder": "upper_arm.L", "hip": "thigh.L"}.get(pivot[0] if pivot else "", "pelvis")
    rest = rig.data.bones[anchor].head_local.copy()
    pv.rotation_quaternion = Euler((math.radians(tilt), 0, 0), "XYZ").to_quaternion()
    bpy.context.view_layer.update()
    m = pv.matrix.copy()
    m.translation += rest - rig.pose.bones[anchor].head - Vector((0, 0, drop))
    pv.matrix = m
    apply_fk(rig, spec.get("fk", {}))
    bpy.context.view_layer.update()
    apply_aim(rig, spec.get("aim", {}))
    added = []
    for limb, (dy, dz) in spec.get("paws", {}).items():
        kind, side = limb.split(".")
        bone, chain = FRONT if kind == "front" else HIND
        pb = rig.pose.bones[f"{bone}.{side}"]
        rest_tip = rig.data.bones[pb.name].tail_local
        target = Vector((rest_tip.x, rest_tip.y + dy, rest_tip.z + dz))
        empty = bpy.data.objects.new(f"ik_{limb}", None)
        bpy.context.scene.collection.objects.link(empty)
        empty.location = rig.matrix_world @ target
        c = pb.constraints.new("IK")
        c.target, c.chain_count, c.use_stretch = empty, chain, False
        added.append((pb, c, empty))
    bpy.context.view_layer.update()
    frozen = {pb.name: pb.matrix.copy() for pb in rig.pose.bones}
    add_scapula_share(rig, frozen)
    for pb, c, empty in added:
        pb.constraints.remove(c)
        bpy.data.objects.remove(empty)
    return frozen


def key_matrices(rig, frozen, name):
    """Writes the frozen pose into bone transforms, parent first, and keys it as its own action."""
    to_rest(rig)
    for pb in sorted(rig.pose.bones, key=lambda p: len(p.parent_recursive)):
        pb.matrix = frozen[pb.name]
        bpy.context.view_layer.update()
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    rig.animation_data_create().action = act
    for pb in rig.pose.bones:
        for path in ("location", "rotation_quaternion", "scale"):
            pb.keyframe_insert(path, frame=1)
    # TRAP: no NLA track here; a live strip overrides the next pose's bones while it is being built
    rig.animation_data.action = None


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    breed, out = args[:2]
    library = args[2] if len(args) > 2 else None   # optional .blend that keeps the baked actions for Blender's pose library
    rig = bpy.data.objects[f"{breed}_rig"]
    for pb in rig.pose.bones:   # drivers do not travel in a GLB; the auto-scapula is a Blender-side helper
        for path in ("rotation_euler", "rotation_quaternion"):
            pb.driver_remove(path)
    bpy.context.view_layer.objects.active = rig
    for name, spec in POSES.items():
        key_matrices(rig, pose_frozen(rig, spec), f"pose_{name}")
    for name, fk in FACES.items():
        to_rest(rig)
        apply_fk(rig, fk)
        bpy.context.view_layer.update()
        face_bones = set(fk) or {"jaw"}
        act = bpy.data.actions.new(f"face_{name}")
        act.use_fake_user = True
        rig.animation_data.action = act
        for b in face_bones:
            rig.pose.bones[b].keyframe_insert("rotation_quaternion", frame=1)
        rig.animation_data.action = None
    to_rest(rig)
    if library:
        bpy.ops.wm.save_as_mainfile(filepath=library, copy=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in [rig] + [o for o in bpy.data.objects if o.parent is rig]:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=out, use_selection=True, export_apply=True, export_animations=True,
                              export_animation_mode="ACTIONS", export_skins=True, export_yup=True)
    print("POSE_DEMO", {"out": out, "poses": list(POSES), "faces": list(FACES)})


if __name__ == "__main__":
    main()
