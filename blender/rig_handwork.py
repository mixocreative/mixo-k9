"""Skin a hand-retopo cage (handwork_export.py output) to the shared K9 skeleton, fitted to the cage first.

Every dog has the same bones (owner's rule). The old `<Breed>_rig` is moved onto the owner's dog (fit_rig_to_cage: the
old weights and joints were the old body's and missed the owner's rebuilt legs and head, 2026-12-16), then the cage is
skinned with Blender's bone-heat weights on the fitted bones. The jaw, tongue and eye bones are left out of the heat and
their share goes to `head`: mouth_from_cut gives the jaw its share from the owner's cut, rig_face_head the eyes and lids.

  blender -b --factory-startup <out>/<id>_cage.blend --python blender/rig_handwork.py -- <src.blend> "<Breed>" <out.blend>
<src.blend> holds `<Breed>_body` and `<Breed>_rig` (e.g. .tmp/dogbuild/all_dogs_mouth_cut.blend). Prints one JSON line.
Trap: bone heat can leave a vertex with no weight (a cage that touches itself); such a vertex takes its nearest weighted
neighbour's row, and the run fails if any is still empty.
"""
import heapq
import json
import math
import sys

import importlib.util
import os

import bpy

_spec = importlib.util.spec_from_file_location("fit_rig_to_cage", os.path.join(os.path.dirname(os.path.abspath(__file__)), "fit_rig_to_cage.py"))
FIT = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(FIT)

FUSED_TO_HEAD = ("jaw", "tongue", "eye")  # not in the heat: the mouth is still closed and the head has no eyes (eye* = eye.L, eyelid.*)


def append(src, name):
    with bpy.data.libraries.load(src) as (data_from, data_to):
        assert name in data_from.objects, f"{name} not in {src}"
        data_to.objects = [name]
    obj = data_to.objects[0]
    bpy.context.scene.collection.objects.link(obj)
    return obj


def fit_bones(rig, cage, body):
    """Move the rig's joints onto the cage (fit_rig_to_cage), in edit mode, in rig space."""
    import numpy as np
    to_rig = rig.matrix_world.inverted()
    cage_co = np.array([to_rig @ cage.matrix_world @ v.co for v in cage.data.vertices])
    old_co = np.array([to_rig @ body.matrix_world @ v.co for v in body.data.vertices])
    head_ids = {body.vertex_groups[n].index for n in ("head", "snout") if n in body.vertex_groups}
    old_head = [old_co[v.index] for v in body.data.vertices if sum(e.weight for e in v.groups if e.group in head_ids) > 0.5]
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    FIT.fit(rig.data.edit_bones, cage_co, old_co, np.array(old_head))
    bpy.ops.object.mode_set(mode="OBJECT")


def heat_weights(cage, rig):
    """Blender's bone-heat skin (Ctrl+P > With Automatic Weights) with the FUSED_TO_HEAD bones not deforming during it."""
    off = [b for b in rig.data.bones if b.name.startswith(FUSED_TO_HEAD) or b.name == "root"]
    for b in off:
        b.use_deform = False
    bpy.ops.object.select_all(action="DESELECT")
    cage.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    for b in off:
        b.use_deform = True
    subsurf_last(cage)


def subsurf_last(cage):
    """Put the owner's Subdivision back, after the Armature. TRAP: the export drops it to rig the cage, and without it the
    rigged dog showed the bare cage (the owner read its corners as a deformed chest, 2026-12-17); before the Armature it
    would deform the dense mesh instead of the cage."""
    for m in [m for m in cage.modifiers if m.type == "SUBSURF"]:
        cage.modifiers.remove(m)
    levels, render = cage.get("k9_subsurf", [2, 2])
    m = cage.modifiers.new("Subdivision", "SUBSURF")
    m.levels, m.render_levels = int(levels), int(render)


def surface_distance(me, seeds):
    """Shortest distance along the mesh's edges from any seed vertex to every vertex (Dijkstra)."""
    nb = [[] for _ in me.vertices]
    for e in me.edges:
        a, b = e.vertices
        d = (me.vertices[a].co - me.vertices[b].co).length
        nb[a].append((b, d))
        nb[b].append((a, d))
    dist = [math.inf] * len(nb)
    heap = [(0.0, s) for s in seeds]
    for s in seeds:
        dist[s] = 0.0
    while heap:
        d, i = heapq.heappop(heap)
        if d > dist[i]:
            continue
        for j, w in nb[i]:
            if d + w < dist[j]:
                dist[j] = d + w
                heapq.heappush(heap, (d + w, j))
    return dist


def fill_empty(cage):
    """A vertex the heat left empty takes its nearest weighted neighbour's weights (edge walk, breadth first)."""
    me = cage.data
    rows = {v.index: [(e.group, e.weight) for e in v.groups if e.weight > 1e-4] for v in me.vertices}
    nbr = {i: [] for i in rows}
    for e in me.edges:
        a, b = e.vertices
        nbr[a].append(b)
        nbr[b].append(a)
    empty = [i for i, r in rows.items() if not r]
    while empty:
        filled = [(i, next(rows[j] for j in nbr[i] if rows[j])) for i in empty if any(rows[j] for j in nbr[i])]
        if not filled:
            break
        for i, r in filled:
            rows[i] = r
            for g, w in r:
                cage.vertex_groups[g].add([i], w, "REPLACE")
        empty = [i for i in empty if not rows[i]]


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
    fit_bones(rig, cage, body)
    cage.vertex_groups.clear()
    heat_weights(cage, rig)
    fill_empty(cage)
    tag_pieces(cage)
    bpy.data.objects.remove(body, do_unlink=True)
    bpy.data.orphans_purge(do_recursive=True)
    unweighted = sum(1 for v in cage.data.vertices if not any(e.weight > 1e-4 for e in v.groups))
    assert unweighted == 0, f"{unweighted} cage vertices have no bone weight"
    bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
    print("RIG_HANDWORK " + json.dumps({"breed": breed, "out": out, "verts": len(cage.data.vertices),
                                        "groups": len(cage.vertex_groups), "unweighted": unweighted}))


if __name__ == "__main__":
    main()
