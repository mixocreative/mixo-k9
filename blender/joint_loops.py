"""Cut edge loops into a rigged hand cage at its joints, so a bend has rings to fold on (owner, 2026-12-17: "you need more
loops to make animation not look weird").

At each joint (the head of a bone in JOINT_BONES, on the fitted rig), JOINT_RINGS loops across the joint are loop-cut into
the cage (a quad ring walked from the edge nearest each plane, split where it meets the plane), each restricted to the part around that joint: the vertices whose strongest weight is the joint's bone or its
parent. A loop cut keeps the cage all quads; a ring that does not close (a non-quad or an open edge) is skipped, as is one that runs along a loop already there (NEAR_END: the owner's own loop).

  blender -b --factory-startup <rigged.blend> --python blender/joint_loops.py -- "<Breed>" <out_cage.blend>
<rigged.blend> is bones_from_photo's output. Keeps the rig; re-skin with bones_from_photo.py (new vertices have no weight).
Prints one JSON line. Trap: the planes are cut on the full mesh (Mirror applied by handwork_export), one side at a time;
both sides' joints are listed so the cage stays symmetric.
"""
import json
import sys

import bmesh
import bpy
from mathutils import Vector

JOINT_BONES = ["forearm", "front_pastern", "front_paw", "shin", "hind_pastern", "hind_paw"]   # + .L/.R
SPINE_JOINTS = ["neck.02", "tail.02", "tail.03", "tail.04", "tail.05"]
JOINT_RINGS = (-0.35, 0.0, 0.35)    # plane offsets in the part's width at the joint (same as imagine_topology)
NEAR_END = 0.2                      # a plane that would split 80% of its edges this near an end runs along an existing loop


def edge_ring(start):
    """Edges of the quad ring through `start` (each next edge is the opposite side of the next quad), or None when the
    ring meets a non-quad or an open edge before closing."""
    ring, e, came = [start], start, None
    while True:
        faces = [f for f in e.link_faces if f is not came]
        if not faces or len(faces[0].edges) != 4:
            return None
        f = faces[0]
        i = list(f.edges).index(e)
        e, came = f.edges[(i + 2) % 4], f
        if e is start:
            return ring
        if e in ring or len(ring) > 400:
            return None
        ring.append(e)


def cut_ring(bm, verts_ok, point, normal, width):
    """Loop-cut the quad ring around the part at the plane (point, normal): the ring starts at the crossing edge nearest
    the joint that runs most along the normal, and each ring edge is split where it meets the plane (clamped into its
    middle). Returns the number of edges cut, "kept" when an existing loop already runs along the plane, -1 when no
    closed ring is found."""
    side = {v: (v.co - point).dot(normal) for v in bm.verts if v.index in verts_ok}
    crossed = [e for e in bm.edges if all(v in side for v in e.verts) and side[e.verts[0]] * side[e.verts[1]] < 0]
    if not crossed:
        return 0
    along = lambda e: abs((e.verts[1].co - e.verts[0].co).normalized().dot(normal))
    dist = lambda e: ((e.verts[0].co + e.verts[1].co) / 2 - point).length
    for start in sorted(crossed, key=lambda e: dist(e) * (2 - along(e)))[:6]:
        ring = edge_ring(start)
        if not ring:
            continue
        mids = [(e.verts[0].co + e.verts[1].co) / 2 for e in ring]
        centre = sum(mids, Vector()) / len(mids)
        # a ring round this part: centred on the joint's axis and crossing it, not one wandering over the body
        if (centre - point).length < 0.75 * width and sum(along(e) for e in ring) > 0.5 * len(ring):
            break
    else:
        return -1
    ts = []
    for e in ring:
        a, b = e.verts
        da, db = (a.co - point).dot(normal), (b.co - point).dot(normal)
        ts.append(min(0.85, max(0.15, da / (da - db))) if da * db < 0 else 0.5)
    if all(t in (0.15, 0.85) for t in ts):
        return "kept"                                   # every edge meets the plane at an end: a loop is already there
    new = []
    for e, t in zip(ring, ts):
        new.append(bmesh.utils.edge_split(e, e.verts[0], t)[1])
    newset = set(new)
    for v in new:
        for f in list(v.link_faces):
            mids = [w for w in f.verts if w in newset]
            if len(mids) == 2 and len(f.verts) == 6:     # a ring quad with both its ring edges split
                bmesh.utils.face_split(f, mids[0], mids[1])
    return len(ring)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    breed, out = argv[0], argv[1]
    rig = bpy.data.objects[f"{breed}_rig"]
    cage = next(o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers))
    groups = {g.index: g.name for g in cage.vertex_groups}
    strongest = {}
    for v in cage.data.vertices:
        if v.groups:
            strongest[v.index] = groups[max(v.groups, key=lambda g: g.weight).group]
    bones = rig.data.bones
    to_cage = cage.matrix_world.inverted() @ rig.matrix_world
    names = [f"{b}.{s}" for b in JOINT_BONES for s in "LR"] + SPINE_JOINTS
    bm = bmesh.new()
    bm.from_mesh(cage.data)
    report = {}
    for name in names:
        bone = bones.get(name)
        if bone is None or bone.parent is None:
            report[name] = "no bone"
            continue
        point = to_cage @ bone.head_local
        normal = ((to_cage.to_3x3() @ (bone.tail_local - bone.head_local)).normalized()
                  + (to_cage.to_3x3() @ (bone.parent.tail_local - bone.parent.head_local)).normalized()).normalized()
        part = {name, bone.parent.name}
        bm.verts.ensure_lookup_table()
        bm.verts.index_update()
        region = {i for i, g in strongest.items() if g in part}
        # width: spread of the part's vertices within one bone-length band of the joint, measured across the plane
        near = [bm.verts[i].co for i in region if i < len(bm.verts) and abs((bm.verts[i].co - point).dot(normal)) < 0.5 * max(bone.length, bone.parent.length)]
        if len(near) < 8:
            report[name] = "part too small"
            continue
        centre = sum(near, Vector()) / len(near)
        width = 2.0 * sum(((c - centre) - normal * (c - centre).dot(normal)).length for c in near) / len(near)
        # only near the joint: an unbounded plane would also cut the other legs and the other side
        n_orig = len(cage.data.vertices)
        reach = lambda v: (v.co - point).length < 1.5 * width
        cuts = []
        for k in JOINT_RINGS:
            p = point + normal * (k * width)
            local = {v.index for v in bm.verts if reach(v) and (v.index in region or v.index >= n_orig)}   # where to start
            made = cut_ring(bm, local, p, normal, width)
            bm.verts.index_update()
            cuts.append(made)
        report[name] = cuts
    bm.to_mesh(cage.data)
    cage.data.update()
    quads = sum(len(p.vertices) == 4 for p in cage.data.polygons)
    bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
    print("JOINT_LOOPS", json.dumps({"breed": breed, "out": out, "verts": len(cage.data.vertices),
                                     "non_quads": len(cage.data.polygons) - quads, "joints": report}))


if __name__ == "__main__":
    main()
