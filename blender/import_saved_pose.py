"""Turns a pose the owner saved on the pose demo page (tools/pose-demo/saved/<name>.json) into a Blender pose.

Run: blender -b <painted.blend> --python blender/import_saved_pose.py -- <Rig> <saved.json> <out.blend>
Writes action "POSE <name>" (fake user) into <out.blend> and prints how far each bone head lands from where the page
had it, so a wrong axis rule shows up as millimetres instead of a quietly bent dog.

The page stores each bone's posed world matrix and its rest world matrix, in the page's own axes, units and origin.
The rest pose is the same on both sides, so the rest heads fix the page-to-Blender map A, and each bone's rest gives
its own frame fix B (glTF bone axes differ from Blender's): posed Blender bone = A @ page posed @ B.
TRAP: do not derive the map by hand from export_yup and Babylon's root node; a hand-made swap was 127 mm off.
"""
import json
import sys

import bpy
import numpy as np
from mathutils import Matrix


def page_matrix(flat):
    """Babylon stores row-vector matrices (translation at 12..14); transpose to the column form Blender uses."""
    return np.array(flat, dtype=float).reshape(4, 4).T


def fit_page_to_blender(rig, saved):
    """Least-squares affine map from page rest heads to Blender rest heads; returns (4x4, mean error mm)."""
    names = [b.name for b in rig.data.bones if b.name in saved]
    page = np.array([list(page_matrix(saved[n]["restWorld"])[:3, 3]) + [1] for n in names])
    blender = np.array([list(rig.matrix_world @ rig.data.bones[n].head_local) for n in names])
    m, *_ = np.linalg.lstsq(page, blender, rcond=None)
    A = np.eye(4)
    A[:3, :] = m.T
    return A, float(np.linalg.norm(page @ m - blender, axis=1).mean())


def main():
    rig_name, path, out = sys.argv[sys.argv.index("--") + 1:][:3]
    data = json.load(open(path, encoding="utf-8"))
    saved = data["bones"]
    rig = bpy.data.objects[rig_name]
    A, rest_err = fit_page_to_blender(rig, saved)
    to_rig = np.array(rig.matrix_world.inverted())
    action = bpy.data.actions.new(f"POSE {data['name']}")
    action.use_fake_user = True
    rig.animation_data_create().action = action
    # TRAP: quaternion keys, like export_pose_demo's key_matrices; a rig left in Euler mode ignores them, so whoever
    # plays this action sets the bones to QUATERNION first (export_pose_demo's to_rest does). Euler also lost 7 mm.
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    # parents first: setting pb.matrix reads the parent's pose, so each parent must be posed and updated before
    for bone in sorted(rig.data.bones, key=lambda b: len(b.parent_recursive)):
        pb = rig.pose.bones[bone.name]
        if bone.name in saved:
            rest_blender = np.array(rig.matrix_world @ bone.matrix_local)
            B = np.linalg.inv(A @ page_matrix(saved[bone.name]["restWorld"])) @ rest_blender
            posed = to_rig @ A @ page_matrix(saved[bone.name]["world"]) @ B
            loc, rot, _ = Matrix(posed.tolist()).decompose()   # drop the fit's small scale/shear, keep turn and place
            pb.matrix = Matrix.LocRotScale(loc, rot, bone.matrix_local.to_scale())
            bpy.context.view_layer.update()
        pb.keyframe_insert("rotation_quaternion", frame=1)
        pb.keyframe_insert("location", frame=1)
    bpy.context.view_layer.update()
    errors = []
    for pb in rig.pose.bones:
        if pb.name in saved:
            want = A @ page_matrix(saved[pb.name]["world"])[:, 3]
            errors.append((float(np.linalg.norm(np.array(rig.matrix_world @ pb.head) - want[:3])), pb.name))
    worst = max(errors)
    print(f"IMPORT {data['name']} from {data['from']}: rest fit {rest_err:.2f} mm, posed heads mean "
          f"{sum(e for e, _ in errors) / len(errors):.2f} mm, worst {worst[0]:.2f} mm ({worst[1]})")
    bpy.data.libraries.write(out, {action}, fake_user=True)


main()
