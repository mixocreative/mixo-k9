"""MV HEAD TARGET - a breed's HEAD target from its multiview Hunyuan run, laid on the fitted v2 dog (plan step R1,
D-HEAD-RETOPO, pick rule 2026-12-15: the head from the mv run, the body from the side run).

  B = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup
  B <fitted.blend> --python blender/reference/mv_head_target.py -- "<Breed>" <id>_mv_hunyuan.glb --out <file.blend> [--neck 396]
      Prints one JSON line (scale, pitch, head fit mm); saves <file.blend>: `<Breed>_target` is now the side
      run's target behind the neck plane plus the mv run's head ahead of it (what retopo_head.py retopologises
      and photo_sheet.py draws as the raw target); the side target is kept as `<Breed>_side_target`, render off.

Why: the mv run's head is straight and symmetric with clean ears (mv-compare/SUMMARY.md), but its body is
6-29 % shorter than the side photo; the fitted body (make_dog_v2.py) keeps the side run's length, so only the
mv HEAD is laid on it, where the side target's head is (the body's neck ring was fitted to that).
How: the head region is what lies ahead of the body's neck plane (the 24-vertex ring `--neck`, cage_v2 order).
Start: the mv head's centre and RMS spread laid on the side head's. Then ICP rounds of retopo_v2.mirror_similarity
(scale, pitch, move in Y and Z): pairs taken BOTH ways (nearest from each cloud), so the free scale does not
shrink (align_head.py's trap: one-way nearest pairs pulled the head 70 % wide). The side target's head is turned
a little (a single side photo); its cloud is taken together with its mirror, so the fit stays centred.
Trap: the mv GLB is metres (clean_reference.py); the importer scales it into this mm scene. Its length is on Y
already (cleaned with --rot 0,0,0, nose to -Y), like the side target.
"""
import importlib.util
import json
import os
import sys

import bpy
import numpy as np
from mathutils import kdtree

BLENDER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location("retopo_v2", os.path.join(BLENDER, "retopo_v2.py"))
rv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rv)

NECK_N = 24
ROUNDS = 30
SAMPLE = 6000


def world_points(obj):
    m = np.array(obj.matrix_world)
    p = np.array([v.co[:] for v in obj.data.vertices])
    return p @ m[:3, :3].T + m[:3, 3]


def tree_of(points):
    kd = kdtree.KDTree(len(points))
    for i, p in enumerate(points):
        kd.insert(p, i)
    kd.balance()
    return kd


def keep_faces(obj, keep_vertex):
    """Deletes every face of `obj` with a vertex not in `keep_vertex`, then the loose vertices."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not all(keep_vertex[v.index] for v in f.verts)], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    name, glb = args[0], args[1]
    out = args[args.index("--out") + 1]
    neck = int(args[args.index("--neck") + 1]) if "--neck" in args else 396
    body, side = bpy.data.objects[f"{name}_body"], bpy.data.objects[f"{name}_target"]
    ring = world_points(body)[neck:neck + NECK_N]
    c = ring.mean(0)
    n = np.linalg.svd(ring - c)[2][2]
    n = n if n[1] < 0 else -n                                  # toward the head (nose to -Y)
    sp = world_points(side)
    goal = sp[(sp - c) @ n > 0]
    goal = np.vstack([goal, goal * (-1, 1, 1)])
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb)
    mv = next(o for o in set(bpy.data.objects) - before if o.type == "MESH")
    p = world_points(mv)
    rng = np.random.default_rng(0)
    head = lambda q: q[(q - c) @ n > 0]
    # start: the head part found the same way on both (the front 30 % of the length, above 55 % of the height)
    # laid centre on centre, sized by spread; the neck plane is only meaningful once the heads roughly meet
    part = lambda q: q[(q[:, 2] > 0.55 * q[:, 2].max()) & (q[:, 1] < q[:, 1].min() + 0.3 * np.ptp(q[:, 1]))]
    a, b = part(p), part(np.vstack([sp, sp * (-1, 1, 1)]))
    spread = lambda q: np.sqrt(((q - q.mean(0)) ** 2).sum(1).mean())
    s0 = spread(b) / spread(a)
    p = (p - a.mean(0) * (0, 1, 1)) * s0 + b.mean(0) * (0, 1, 1)
    gk = tree_of(goal)
    total = (s0, np.eye(3))
    for _ in range(ROUNDS):
        src = head(p)
        src = src[rng.choice(len(src), min(SAMPLE, len(src)), replace=False)]
        sk = tree_of(src)
        dst = goal[rng.choice(len(goal), min(SAMPLE, len(goal)), replace=False)]
        pairs_a = np.array([gk.find(q)[0] for q in src])
        pairs_b = np.array([sk.find(q)[0] for q in dst])
        s, r, t = rv.mirror_similarity(np.vstack([src, pairs_b]), np.vstack([pairs_a, dst]))
        p = s * p @ r.T + t
        total = (total[0] * s, r @ total[1])
    src = head(p)
    there = np.array([gk.find(q)[2] for q in src])
    back = np.array([tree_of(src).find(q)[2] for q in head(sp)])
    stats = lambda d: [round(float(d.mean()), 2), round(float(np.percentile(d, 95)), 2), round(float(d.max()), 2)]
    # the composite: the side target behind the neck plane, the mv head ahead of it
    mv.data.vertices.foreach_set("co", p.astype(np.float32).ravel())
    mv.matrix_world.identity()
    mv.data.update()
    keep_faces(mv, (p - c) @ n > 0)
    rear = side.copy()
    rear.data = side.data.copy()
    rear.matrix_world.identity()
    rear.data.vertices.foreach_set("co", sp.astype(np.float32).ravel())
    keep_faces(rear, (sp - c) @ n <= 0)
    for o in list(rear.vertex_groups):
        rear.vertex_groups.remove(o)
    for coll in side.users_collection:
        coll.objects.link(rear)
        coll.objects.link(mv) if mv.name not in coll.objects else None
    for coll in list(mv.users_collection):
        if coll not in side.users_collection:
            coll.objects.unlink(mv)
    side.name, side.hide_render = f"{name}_side_target", True
    with bpy.context.temp_override(active_object=mv, selected_editable_objects=[mv, rear], selected_objects=[mv, rear]):
        bpy.ops.object.join()
    mv.name = mv.data.name = f"{name}_target"
    mv["k9_head_from"] = os.path.basename(glb)
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
    pitch = float(np.degrees(np.arctan2(total[1][2, 1], total[1][1, 1])))
    print(json.dumps({"k9": "mv-head-target", "breed": name, "glb": os.path.basename(glb), "scale": round(total[0], 4),
                      "pitchDeg": round(pitch, 2), "headMm": {"mvToSide": stats(there), "sideToMv": stats(back)}, "out": out}))


if __name__ == "__main__":
    main()
