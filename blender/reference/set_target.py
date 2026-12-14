"""SET TARGET - makes a cleaned reference (clean_reference.py output, metres) a breed's `<Breed>_target` in a
build file, in mm, with the ear-own and tail-own vertex groups make_dog.py reads.

  B = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup
  B in.blend --python blender/reference/set_target.py -- "<Breed>" <target.glb> [--out other.blend]

Use after make_breed.py --reference <target.glb> fitted the breed's start cage and joints to it (that file
is in metres): this swaps the body's Multires for the Subdivision make_dog starts from, converts the file
to mm (to_mm.py), imports the target (the importer scales its metre numbers x1000 into the mm scene),
replaces whatever the Reference collection held, and tags:
  - region.ear-own.L/.R: what stands above the crown (the highest middle point of the head) off the middle;
  - region.tail-own: what lies behind the tail's first bone and above its root less one bone length.
Traps: the ear tag fits UPRIGHT ears (French Bulldog); a drop ear hangs below the crown and is not found
(make_dog then shapes the master's ear as its own). Look at the target before building.
Trap: a screw tail lying on the rump (French Bulldog) is in front of the tail's first bone and is not
found either: region.tail-own stays empty and make_dog lays its template tail.
"""
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import k9_panel as k9  # noqa: E402
import to_mm  # noqa: E402


def tag_parts(obj, rig):
    """Adds region.ear-own.L/.R and region.tail-own to `obj` (points in mm, dog frame), placed by the rig."""
    p = np.array([v.co[:] for v in obj.data.vertices])
    skull = rig.data.bones["head"].head_local
    head = p[(p[:, 1] < skull.y) & (p[:, 2] > skull.z - rig.data.bones["head"].length)]
    half = np.abs(head[:, 0]).max()
    crown = head[np.abs(head[:, 0]) < 0.15 * half, 2].max()
    behind = p[:, 1] < skull.y + rig.data.bones["head"].length       # ears sit over the back of the skull
    for side, sign in (("L", 1), ("R", -1)):
        ear = np.nonzero(behind & (p[:, 2] > crown) & (sign * p[:, 0] > 0.25 * half))[0]
        obj.vertex_groups.new(name=f"region.ear-own.{side}").add(ear.tolist(), 1.0, "REPLACE")
    root = rig.data.bones["tail.01"]
    tail = np.nonzero((p[:, 1] > root.head_local.y) & (p[:, 2] > root.head_local.z - root.length))[0]
    obj.vertex_groups.new(name="region.tail-own").add(tail.tolist(), 1.0, "REPLACE")


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    name, glb = args[0], args[1]
    coll = k9.find_dog(name)
    body = next(o for o in coll.all_objects if o.type == "MESH" and o.name.endswith("_body"))
    rig = k9.dog_rig(coll)
    for md in [m for m in body.modifiers if m.type == "MULTIRES"]:   # make_dog lays its own detail
        body.modifiers.remove(md)
        sub = body.modifiers.new("Subdivision", "SUBSURF")
        sub.levels = sub.render_levels = 2
        bpy.context.view_layer.objects.active = body
        bpy.ops.object.modifier_move_to_index(modifier=sub.name, index=0)
    to_mm.to_mm()
    home = bpy.data.collections["Reference" if name == "Labrador" else f"Reference {name}"]
    for o in list(home.objects):
        bpy.data.objects.remove(o)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb)
    target = next(o for o in set(bpy.data.objects) - before if o.type == "MESH")
    for col in list(target.users_collection):
        col.objects.unlink(target)
    home.objects.link(target)
    bpy.context.view_layer.objects.active = target
    target.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    target.name = target.data.name = name + "_target"
    tag_parts(target, rig)
    counts = {g.name: sum(1 for v in target.data.vertices if any(e.group == g.index for e in v.groups)) for g in target.vertex_groups}
    print({"k9": "set-target", "breed": name, "verts": len(target.data.vertices), "dims_mm": [round(d) for d in target.dimensions], "tags": counts})
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    bpy.context.preferences.filepaths.save_version = 0
    out = args[args.index("--out") + 1] if "--out" in args else bpy.data.filepath
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)


if __name__ == "__main__":
    main()
