"""Rig an owner-made low-poly dog: the owner's Dachshund skeleton, moved to the breed's joints, skinned to the new mesh.

The owner models the body (a half mesh with Mirror) and an `eyeball` object; this puts the bones in and paints weights.
Bones come from breed_from_cage (same joints file, same head landmarks), weights from bones_from_photo's clean-up of
Blender's bone heat. The owner's poses are carried over in rig space and the IK controls re-installed.

  blender -b <lowpoly.blend> --python blender/rig_lowpoly.py -- <owner.blend> POSES <joints.json> <Breed> <mesh> <out.blend>
<lowpoly.blend> is the owner's file (run without --factory-startup so their units stay). <mesh> names the body object.
The mesh must sit on the joints file's frame: raw units x mm_per_unit, paws at z = 0 (lowpoly_from_raw made it so).
TRAP: bone heat runs on the half mesh only; the Mirror modifier must stay before the Armature (mirrored .L -> .R groups),
and the .R bones' heat on the midline is cleared, or the mirrored side gets both sides' weights.
"""
import importlib.util
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(__file__))
import breed_from_cage as BFC  # noqa: E402
import ik_controls  # noqa: E402

_spec = importlib.util.spec_from_file_location("bones_from_photo", os.path.join(os.path.dirname(__file__), "bones_from_photo.py"))
BFP = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(BFP)


def place_eyes(rig, eye_obj):
    """Moves eye.L/.R to the owner's eyeball centre (the head map lands them on the Dachshund's socket)."""
    co = [eye_obj.matrix_world @ v.co for v in eye_obj.data.vertices]
    c = sum(co, Vector()) / len(co)
    to_rig = rig.matrix_world.inverted()
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for side, sx in ((".L", 1), (".R", -1)):
        b = rig.data.edit_bones.get("eye" + side)
        if b:
            d = b.tail - b.head
            b.head = to_rig @ Vector((sx * abs(c.x), c.y, c.z))
            b.tail = b.head + d
    bpy.ops.object.mode_set(mode="OBJECT")
    return [round(x, 1) for x in c]


LEG_JOINTS = (("forearm", "front_pastern"), ("front_pastern", "front_paw"), ("shin", "hind_pastern"),
              ("hind_pastern", "hind_paw"))   # elbow and knee stay: their slice runs into the body


def centre_legs(rig, body):
    """Puts the wrist, hock, both ankles and the toe tips in the middle of the owner's own leg, slice by slice.
    TRAP: the joints file was read off the raw scan; the owner reshaped the legs, and a pastern 25 mm in front of its
    leg let the chest bone take the paw (it smeared into a sheet in every pose that lifts a front leg, 2026-12-17)."""
    co = np.array([v.co[:] for v in body.data.vertices])
    side = 1.0 if co[:, 0].sum() > 0 else -1.0

    def section(z, y, half):
        k = co[(co[:, 0] * side > 8) & (np.abs(co[:, 2] - z) < half) & (np.abs(co[:, 1] - y) < 60)]
        k = k[np.argsort(k[:, 1])]
        run = max(np.split(k, np.where(np.diff(k[:, 1]) > 20)[0] + 1), key=len)   # the leg, not a paw or tail beside it
        return run
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb, moved = rig.data.edit_bones, {}
    for s, sx in (("L", side), ("R", -side)):
        for up, down in LEG_JOINTS:
            p = eb[f"{down}.{s}"].head.copy()
            k = section(p.z, p.y, 4.0)
            q = Vector((sx * abs(k[:, 0].mean()), (k[:, 1].min() + k[:, 1].max()) / 2, p.z))
            eb[f"{up}.{s}"].tail = eb[f"{down}.{s}"].head = q
            moved[f"{down}.{s}"] = round((q - p).length, 1)
        for paw in ("front_paw", "hind_paw"):   # toe tip: the front of the foot near the floor
            b = eb[f"{paw}.{s}"]
            k = section(b.tail.z, b.head.y, 6.0)
            b.tail = Vector((sx * abs(k[:, 0].mean()), k[:, 1].min() + 8.0, b.tail.z))
    bpy.ops.object.mode_set(mode="OBJECT")
    return moved


CHIN_FADE_MM = 30.0   # chin_to_head: neck weight fades out over this much in front of the head joint


def chin_to_head(rig, body):
    """Hands the neck bones' share of everything in front of the head joint to `head`. TRAP: the neck bones run under
    the jaw, so bone heat gave the chin ~0.4 neck, and turning the head (look back) tore the lower jaw off the head,
    left hanging with the neck (2026-12-17). Returns points changed."""
    hy = (rig.matrix_world @ rig.data.bones["head"].head_local).y
    head = body.vertex_groups.get("head") or body.vertex_groups.new(name="head")
    necks = [g for g in body.vertex_groups if g.name.startswith("neck")]
    changed = 0
    for v in body.data.vertices:
        keep = min(1.0, max(0.0, ((body.matrix_world @ v.co).y - (hy - CHIN_FADE_MM)) / CHIN_FADE_MM))
        if keep >= 1.0:
            continue
        for e in [e for e in v.groups if body.vertex_groups[e.group] in necks and e.weight > 0]:
            head.add([v.index], e.weight * (1 - keep), "ADD")
            body.vertex_groups[e.group].add([v.index], e.weight * keep, "REPLACE")
            changed += 1
    return changed


def skin_body(rig, body):
    """Bone heat on the half mesh, cross-side weights cleared, ears and chest cleaned, empties filled."""
    sub = next((m for m in body.modifiers if m.type == "SUBSURF"), None)
    body["k9_subsurf"] = [sub.levels, sub.render_levels] if sub else [1, 1]
    for m in body.modifiers:
        if m.type == "MIRROR":
            m.use_mirror_vertex_groups = True
    body.vertex_groups.clear()
    BFP.RIG.heat_weights(body, rig)
    left = 1.0 if (rig.matrix_world @ rig.data.bones["upper_arm.L"].head_local).x > 0 else -1.0
    half = 1.0 if sum(v.co.x for v in body.data.vertices) > 0 else -1.0
    assert half == left, "the half mesh is the dog's right side; the .L bones would not reach it"
    report = {"cross_side_dropped": BFP.clear_cross_side(body, left, BFP.CROSS_MARGIN_MM),
              "ear_flap_verts": BFP.weight_ears(body, rig), "leg_off_chest": BFP.keep_legs_off_chest(body, rig)}
    report["chin_to_head"] = chin_to_head(rig, body)
    BFP.RIG.fill_empty(body)
    empty = sum(1 for v in body.data.vertices if not any(e.weight > 1e-4 for e in v.groups))
    assert empty == 0, f"{empty} vertices have no bone weight"
    return report


def skin_eyeball(rig, eye_obj):
    """The eyeball follows eye.L whole; its Mirror makes the eye.R copy."""
    eye_obj.parent, eye_obj.matrix_parent_inverse = rig, rig.matrix_world.inverted()
    eye_obj.vertex_groups.clear()
    eye_obj.vertex_groups.new(name="eye.L").add(range(len(eye_obj.data.vertices)), 1.0, "REPLACE")
    arm = eye_obj.modifiers.new("Armature", "ARMATURE")
    arm.object = rig
    while eye_obj.modifiers.find("Armature") > eye_obj.modifiers.find("Mirror") + 1:
        bpy.context.view_layer.objects.active = eye_obj
        bpy.ops.object.modifier_move_up(modifier="Armature")


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    src, prefix, joints, breed, mesh, out = args[:6]
    assert not os.path.exists(out), f"{out} exists; pick a new name (never overwrite the owner's files)"
    spec = json.load(open(joints, encoding="utf-8"))
    body, eye_obj = bpy.data.objects[mesh], bpy.data.objects.get("eyeball")
    rig, meshes, actions = BFC.append_rig(src, prefix, breed)
    rig.matrix_world = Matrix()   # the frame below maps joints straight into world space
    bpy.context.view_layer.update()
    cage = next(o for o in meshes if o.name.startswith(f"{breed}_cage"))
    spec["_nose_old"] = list(min((cage.matrix_world @ v.co for v in cage.data.vertices), key=lambda p: p.y))
    old_poses = BFC.bake_fk(rig, cage, actions)
    M = BFC.bone_moves(rig, spec, {"x0": 0.0, "y0": 0.0, "z0": 0.0})
    BFC.move_bones(rig, M)
    for o in meshes:   # the Dachshund's own skin, eyes, teeth and tongue: the owner's mesh replaces them
        bpy.data.objects.remove(o)
    eyes = place_eyes(rig, eye_obj) if eye_obj else None
    legs = centre_legs(rig, body)
    report = skin_body(rig, body)
    report["legs_moved_mm"] = legs
    if eye_obj:
        skin_eyeball(rig, eye_obj)
    BFC.retarget_poses(rig, body, old_poses)
    report["ik"] = ik_controls.install(rig, f"{breed}_pose_")
    print("RIG_LOWPOLY", {"head_fit_mm": round(spec["_head_err"], 1), "eye_centre": eyes, **report})
    bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)


if __name__ == "__main__":
    main()
