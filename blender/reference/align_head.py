"""
ALIGN HEAD - lays a Hunyuan3D reconstruction made from a breed's close-up photo (head-front.png, a
whole dog seen from the front) onto that breed's body target in dogs.blend, and saves it as the HEAD AND
EAR target `reference/<id>_head_hunyuan.glb` (mm, the dog's frame: nose to -Y, Z up, X = 0 the middle).

  B = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup
  B dogs.blend --python blender/reference/align_head.py -- <id> <raw.glb> [--faces 80000]

Why: the body target is made from side.png alone; its face is soft, its eyes closed slits and one ear a
spike (French Bulldog). The front photo shows the face whole, and its reconstruction has open eyes, the
stop, the wrinkles, the nose pad and both bat ears (2026-12-14, raw renders compared). make_dog.py takes
the head and ears from this file and the body from the side one.
How: (1) decimated to `--faces` (the raw output is ~750,000 triangles); (2) scaled so its height is the
body target's, stood on the floor, centred on X = 0; (3) a move-turn-scale (ICP, Umeyama), 25 rounds on the whole dog; then the head (points above 55 %
of the height in the front 30 % of the length) sized by its spread against the body target's head, and moved
(ICP, up and across only) 20 rounds; front to back it is stretched between two anchors: its ear
roots on the rig's ear bones, its nose on the body target's nose (ear_points: upright ears only).
Prints one JSON line with the scale and the head fit left (mm, mean nearest distance).
Traps: the reconstruction is a whole dog too; only its head is used (make_dog cuts it at the skull's
back). The file is in mm: import it into a mm scene (the importer would scale a metre number x1000).
"""

import json
import os
import sys

import bpy
import numpy as np
from mathutils import kdtree


def points_of(obj):
    m = np.array(obj.matrix_world)
    p = np.array([v.co[:] for v in obj.data.vertices])
    return p @ m[:3, :3].T + m[:3, 3]


def head_part(p):
    h = p[:, 2].max()
    y0 = p[:, 1].min()
    return p[(p[:, 2] > 0.55 * h) & (p[:, 1] < y0 + 0.3 * np.ptp(p[:, 1]))]


def ear_points(head):
    """The points of the two ears of a head: above the crown (the highest point within the middle 15 %),
    off the middle. Fits upright ears; a drop ear lies below the crown and is not found."""
    half = np.abs(head[:, 0]).max()
    crown = head[np.abs(head[:, 0]) < 0.15 * half, 2].max()
    return head[(head[:, 2] > 0.98 * crown) & (np.abs(head[:, 0]) > 0.25 * half)]


def umeyama(src, dst):
    a, b = src.mean(0), dst.mean(0)
    u, s, vt = np.linalg.svd((dst - b).T @ (src - a))
    d = np.diag([1, 1, np.sign(np.linalg.det(u @ vt))])
    turn = u @ d @ vt
    scale = (s * np.diag(d)).sum() / ((src - a) ** 2).sum()
    return scale, turn, b - scale * turn @ a


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    breed_id, raw = args[0], args[1]
    faces = int(args[args.index("--faces") + 1]) if "--faces" in args else 80000
    name = next(c.name for c in bpy.data.collections if c.get("k9_dog") and c.name.lower().replace(" ", "-") == breed_id)
    target = bpy.data.objects[name + "_target"]
    goal = points_of(target)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=raw)
    meshes = [o for o in set(bpy.data.objects) - before if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    head = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    dec = head.modifiers.new("d", "DECIMATE")
    dec.ratio = min(1.0, faces / max(len(head.data.polygons), 1))
    bpy.ops.object.modifier_apply(modifier=dec.name)
    p = points_of(head)
    # (2) rough: same height, on the floor, centred
    s0 = np.ptp(goal[:, 2]) / np.ptp(p[:, 2])
    p = (p - [p[:, 0].mean(), p[:, 1].mean(), p[:, 2].min()]) * s0 + [0, goal[:, 1].mean(), goal[:, 2].min()]
    # (3) ICP of the head onto the body target's head
    tree = kdtree.KDTree(len(goal))
    for i, q in enumerate(goal):
        tree.insert(q, i)
    tree.balance()
    total = (1.0, np.eye(3), np.zeros(3))
    rng = np.random.default_rng(0)
    for _ in range(25):                                       # the whole dog first: the head's place
        src = p[rng.choice(len(p), min(6000, len(p)), replace=False)]
        dst = np.array([tree.find(q)[0] for q in src])
        s, r, t = umeyama(src, dst)
        p = s * p @ r.T + t
    # Then the head alone. Trap: ICP with a free scale on nearest points shrinks the source (each point
    # pulled to the nearest, inside); the head came out 70 % wide, sunk in the neck. So its size is set
    # by the spread of the two heads, and the rounds after that only move it.
    mine, theirs = head_part(p), head_part(goal)
    grow = np.sqrt(((theirs - theirs.mean(0)) ** 2).sum(1).mean() / ((mine - mine.mean(0)) ** 2).sum(1).mean())
    p = (p - mine.mean(0)) * grow + theirs.mean(0)
    for _ in range(20):
        src = head_part(p)
        src = src[rng.choice(len(src), min(4000, len(src)), replace=False)]
        p = p + (np.array([tree.find(q)[0] for q in src]) - src).mean(0) * (1, 0, 1)   # up and across only
    # Front to back, between two anchors: the ears' roots go on the rig's ear bones and the nose on the
    # body target's nose (both from the side photo, which saw the head's depth). A front photo only guesses
    # depth: the French Bulldog's came out 30 % short (nose to ear back 88 mm, the side photo ~128 mm).
    # Trap: the body target's own ears are a spike and a stub; anchor on its NOSE, never its ears.
    rig = bpy.data.objects[name + "_rig"]
    root_y = np.mean([(rig.matrix_world @ rig.data.bones[f"ear.01.{side}"].head_local).y for side in "LR"])
    ears = ear_points(head_part(p))
    low = ears[ears[:, 2] < np.percentile(ears[:, 2], 20)]
    nose_goal, nose_now, root_now = head_part(goal)[:, 1].min(), head_part(p)[:, 1].min(), low[:, 1].mean()
    stretch = (root_y - nose_goal) / (root_now - nose_now)
    # the ears above the crown are only moved, not stretched: stretched, a front run's forward lean doubles
    near = head_part(p)
    half = np.abs(near[:, 0]).max()
    crown = near[np.abs(near[:, 0]) < 0.15 * half, 2].max()
    ear_w = np.clip((p[:, 2] - 0.85 * crown) / (0.1 * crown), 0, 1) * (np.abs(p[:, 0]) > 0.25 * half)
    p[:, 1] = root_y + (p[:, 1] - root_now) * (stretch * (1 - ear_w) + ear_w)
    shift = root_y - root_now
    src = head_part(p)
    left = float(np.mean([tree.find(q)[2] for q in src]))
    head.data.vertices.foreach_set("co", p.astype(np.float32).ravel())
    head.matrix_world.identity()
    head.data.update()
    out = args[args.index("--out") + 1] if "--out" in args else os.path.join(os.path.dirname(os.path.abspath(__file__)), f"{breed_id}_head_hunyuan.glb")
    bpy.ops.object.select_all(action="DESELECT")
    head.select_set(True)
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_yup=True, export_materials="NONE",
                              export_normals=False, export_texcoords=False)
    print(json.dumps({"k9": "align-head", "breed": breed_id, "out": out, "faces": len(head.data.polygons),
                      "heightScale": round(float(s0), 4), "headFitMm": round(left, 2), "earRootShiftMm": round(float(shift), 1), "depthStretch": round(float(stretch), 3)}))


if __name__ == "__main__":
    main()
