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


def main():
    breed, bones_json, out = sys.argv[sys.argv.index("--") + 1:][:3]
    rig = bpy.data.objects[f"{breed}_rig"]
    cage = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("_cage"))
    px = json.load(open(bones_json))
    to_rig = rig.matrix_world.inverted() @ cage.matrix_world
    cage_co = np.array([v.co[:] for v in cage.data.vertices])
    to_yz = photo_to_cage(px["_bbox"], cage_co)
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
    # eye and lid bones stay put: add_eyeballs.py finds the owner's carved eye slit from the cage and moves them there
    # (the photo map put the eye 9 mm off, and the slit search then took a 48 mm crease for the eye)
    placed += [b.name for b in eb if b.name.startswith(("eye.", "eyelid."))]
    if "root" in eb and "pelvis" in eb:  # the ground under the pelvis
        p = eb["pelvis"].head.copy()
        floor = (to_rig @ Vector((0, 0, cage_co[:, 2].min()))).z
        eb["root"].head, eb["root"].tail = Vector((p.x, p.y, floor)), Vector((p.x, p.y - 40.0, floor))
        placed.append("root")
    # roll: every bone's X axis lateral, so a rotation about X folds it front-to-back (the fit's old rolls swung a bent
    # elbow's paw 52 mm sideways). Z faces up on a lying bone, forward (-y) on a standing one.
    up, fwd = to_rig.to_3x3() @ Vector((0, 0, 1)), to_rig.to_3x3() @ Vector((0, -1, 0))
    for b in eb:
        b.align_roll(fwd if abs(b.vector.normalized().dot(up.normalized())) > 0.7 else up)
    bpy.ops.object.mode_set(mode="OBJECT")
    missing = [b.name for b in rig.data.bones if b.name not in placed]
    cage.vertex_groups.clear()
    RIG.heat_weights(cage, rig)
    cross = clear_cross_side(cage, left, CROSS_MARGIN_MM)
    RIG.fill_empty(cage)
    RIG.tag_pieces(cage)
    unweighted = sum(1 for v in cage.data.vertices if not any(e.weight > 1e-4 for e in v.groups))
    assert unweighted == 0, f"{unweighted} cage vertices have no bone weight"
    bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
    print("BONES_FROM_PHOTO " + json.dumps({"breed": breed, "out": out, "placed": len(placed), "not_placed": missing,
                                            "groups": len(cage.vertex_groups), "cross_side_dropped": cross}))


if __name__ == "__main__":
    main()
