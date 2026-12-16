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
from mathutils import Euler, Vector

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
    "sit": {"hips": (0, -24, "shoulder"), "paws": {"front.L": (0, 0), "front.R": (0, 0)},
            "fk": {"thigh.L": (85, 0, 0), "thigh.R": (85, 0, 0), "shin.L": (-110, 0, 0), "shin.R": (-110, 0, 0), "hind_pastern.L": (55, 0, 0), "hind_pastern.R": (55, 0, 0), "neck.01": (12, 0, 0)}},
    "lie_down": {"hips": (55, 0), "paws": {"front.L": (-95, 0), "front.R": (-95, 0)}, "fk": {"thigh.L": (85, 0, 0), "thigh.R": (85, 0, 0), "shin.L": (-120, 0, 0), "shin.R": (-120, 0, 0), "hind_pastern.L": (80, 0, 0), "hind_pastern.R": (80, 0, 0)}},
    "play_bow": {"hips": (0, 14, "hip"), "paws": {"front.L": (-80, 0), "front.R": (-80, 0)}, "fk": {"tail.01": (-25, 0, 0)}},
    "beg": {"hips": (20, -50, "hip"),
            "fk": {"thigh.L": (60, 0, 0), "thigh.R": (60, 0, 0), "shin.L": (-120, 0, 0), "shin.R": (-120, 0, 0), "hind_pastern.L": (80, 0, 0), "hind_pastern.R": (80, 0, 0), "upper_arm.L": (-30, 0, 0), "upper_arm.R": (-30, 0, 0), "forearm.L": (70, 0, 0), "forearm.R": (70, 0, 0), "neck.01": (30, 0, 0), "head": (15, 0, 0)}},
    "look_back": {"fk": {"spine.03": (0, 0, 12), "spine.04": (0, 0, 15), "neck.01": (0, 0, 30), "neck.02": (0, 0, 25)}},
    "scratch": {"hips": (0, -24, "shoulder"), "paws": {"front.L": (0, 0), "front.R": (0, 0)},
                "fk": {"thigh.L": (60, 0, 0), "thigh.R": (85, 0, 0), "shin.L": (-40, 0, 0), "shin.R": (-120, 0, 0), "hind_pastern.L": (20, 0, 0), "hind_pastern.R": (80, 0, 0), "neck.01": (0, 0, 20), "head": (0, 20, 0)}},
}
FACES = {
    "neutral": {},
    "mouth_open": {"jaw": (-25, 0, 0)},
    "pant": {"jaw": (-30, 0, 0), "tongue.02": (-15, 0, 0), "tongue.03": (-20, 0, 0), "tongue.04": (-15, 0, 0)},
    "alert_ears": {"ear.01.L": (-10, 0, 43), "ear.01.R": (-10, 0, -43), "ear.02.L": (0, 0, -20), "ear.02.R": (0, 0, 20)},
    "one_ear_up": {"ear.01.L": (-10, 0, 43), "ear.02.L": (0, 9, 85)},
    "head_tilt": {"head": (0, 25, 0), "ear.01.R": (0, 0, -15)},
    "look_left": {"eye.L": (0, 0, 20), "eye.R": (0, 0, 20)},
    "look_right": {"eye.L": (0, 0, -20), "eye.R": (0, 0, -20)},
}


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
