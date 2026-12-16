"""Skin a hand-retopo cage (handwork_export.py output) to the shared K9 skeleton by copying weights from the old body.

Every dog has the same bones (owner's rule), so the old `<Breed>_body` already carries correct body weights in the
right place; the owner's cage only needs them moved across by surface proximity. This is the body pass only:
the mouth, eye and lid weights come after the owner's mouth cut (rig_face_head), and are not made here.

  blender -b --factory-startup <out>/<id>_cage.blend --python blender/rig_handwork.py -- <src.blend> "<Breed>" <out.blend>
<src.blend> holds `<Breed>_body` and `<Breed>_rig` (e.g. .tmp/dogbuild/all_dogs_mouth_cut.blend). Prints one JSON line.
Trap: the source body's own ears/jaw/tongue groups land on the cage head too; they go to `head` here, because the
mouth is closed and the ears are part of the head until the owner cuts them (same rule as package_r_dog).
"""
import json
import sys

import bpy

FUSED_TO_HEAD = ("jaw", "tongue", "ear", "eye")  # bone prefixes that may not move alone on a closed, uncut, eyeless head (eye* = eye.L, eyelid.*)


def append(src, name):
    with bpy.data.libraries.load(src) as (data_from, data_to):
        assert name in data_from.objects, f"{name} not in {src}"
        data_to.objects = [name]
    obj = data_to.objects[0]
    bpy.context.scene.collection.objects.link(obj)
    return obj


def transfer_weights(cage, body, k=4):
    """Copy every vertex group of `body` onto `cage`: inverse-distance blend of the k nearest body base vertices (world).
    Not the Data Transfer modifier: on the Multires + Armature body it put 1201 of 2486 Golden Retriever cage vertices
    on `head` and none on any .L bone or the tail (seen 2026-12-16)."""
    from mathutils.kdtree import KDTree
    bw = body.matrix_world
    tree = KDTree(len(body.data.vertices))
    for v in body.data.vertices:
        tree.insert(bw @ v.co, v.index)
    tree.balance()
    src = {g.index: g.name for g in body.vertex_groups}
    dst = {name: cage.vertex_groups.new(name=name) for name in src.values()}
    cw = cage.matrix_world
    for v in cage.data.vertices:
        acc = {}
        hits = tree.find_n(cw @ v.co, k)
        total = sum(1 / max(d, 1e-3) for _, _, d in hits)
        for _, i, d in hits:
            for e in body.data.vertices[i].groups:
                acc[src[e.group]] = acc.get(src[e.group], 0) + e.weight / max(d, 1e-3) / total
        for name, w in acc.items():
            if w > 1e-4:
                dst[name].add([v.index], w, "REPLACE")


def fuse_to_head(cage, bones):
    head = cage.vertex_groups.get("head")
    assert head is not None, "source has no `head` group"
    for name in [g.name for g in cage.vertex_groups if g.name.startswith(FUSED_TO_HEAD) and g.name in bones]:
            g = cage.vertex_groups[name]
            for v in cage.data.vertices:
                for e in v.groups:
                    if e.group == g.index and e.weight > 0:
                        head.add([v.index], e.weight, "ADD")
            cage.vertex_groups.remove(g)


def tag_pieces(cage):
    """Write `k9_r1_piece` (0 body, 1 head) per face: mouth_from_cut lets the jaw reach only piece-1 faces and calls
    pieces 0 and 1 the skin. A face is head when `head` + `snout` carry over half its vertices' weight."""
    head_ids = {cage.vertex_groups[n].index for n in ("head", "snout") if n in cage.vertex_groups}
    share = [sum(e.weight for e in v.groups if e.group in head_ids) for v in cage.data.vertices]
    attr = cage.data.attributes.get("k9_r1_piece") or cage.data.attributes.new("k9_r1_piece", "INT", "FACE")
    for p in cage.data.polygons:
        attr.data[p.index].value = int(sum(share[i] for i in p.vertices) / len(p.vertices) > 0.5)


def main():
    src, breed, out = sys.argv[sys.argv.index("--") + 1:][:3]
    cage = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("_cage"))
    body = append(src, f"{breed}_body")
    # The body brings its parent rig in with it (unlinked); appending the rig again makes a second copy that moving
    # does not move the body with (the first run's lopsided weights). Use the body's own parent.
    rig = body.parent if body.parent and body.parent.name.startswith(f"{breed}_rig") else append(src, f"{breed}_rig")
    if rig.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(rig)
    # The all-dogs file spreads the dogs along X (all_dogs_file k9_offset_x); the cage is centred on x = 0, so put the
    # symmetric body back on x = 0 first, else every weight lands on one side (seen: upper_arm.L moved 0 verts).
    bpy.context.view_layer.update()
    xs = [(body.matrix_world @ v.co).x for v in body.data.vertices]
    shift = -(min(xs) + max(xs)) / 2
    for o in (body, rig):
        if o.parent is None:
            o.location.x += shift
    bpy.context.view_layer.update()
    bones = {b.name for b in rig.data.bones}
    cage.vertex_groups.clear()
    transfer_weights(cage, body)
    fuse_to_head(cage, bones)
    # By name, never a list of group refs: removing one re-indexes the rest and a stale ref removes the wrong group
    # (that lost every .L bone and the tail on the first Golden Retriever run).
    for name in [g.name for g in cage.vertex_groups if g.name not in bones]:  # regions, lids: later passes
        cage.vertex_groups.remove(cage.vertex_groups[name])
    bpy.ops.object.select_all(action="DESELECT")
    cage.select_set(True)
    bpy.context.view_layer.objects.active = cage
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    tag_pieces(cage)
    arm = cage.modifiers.new("Armature", "ARMATURE")
    arm.object = rig
    cage.parent = rig
    bpy.data.objects.remove(body, do_unlink=True)
    bpy.data.orphans_purge(do_recursive=True)
    unweighted = sum(1 for v in cage.data.vertices if not any(e.weight > 1e-4 for e in v.groups))
    assert unweighted == 0, f"{unweighted} cage vertices have no bone weight"
    bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
    print("RIG_HANDWORK " + json.dumps({"breed": breed, "out": out, "verts": len(cage.data.vertices),
                                        "groups": len(cage.vertex_groups), "unweighted": unweighted}))


main()
