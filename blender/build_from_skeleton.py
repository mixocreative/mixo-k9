"""Build an all-quad dog body from shape_skeleton.py's skeleton with Blender's Skin modifier, then apply it.

Every skeleton point becomes one ring of the body (the rings of imagine_topology's picture), sized by its side thickness
and front width; branches (legs, neck, tail, ears) are joined by the Skin modifier as quads.

  blender -b <owner startup> --python blender/build_from_skeleton.py -- <skeleton.json> "<Breed>" <out.blend>
Prints one JSON line. Trap: the Skin modifier's two radii are across its own frame, not world axes; radius[0] is
the width and radius[1] the side thickness here, checked by eye on the Dachshund.
"""
import json
import sys

import bpy

SUBSURF_LEVELS = 2


def main():
    sk_path, breed, out = sys.argv[sys.argv.index("--") + 1:][:3]
    sk = json.load(open(sk_path))
    me = bpy.data.meshes.new(f"{breed}_scratch")
    me.from_pydata([v[:3] for v in sk["verts"]], sk["edges"], [])
    obj = bpy.data.objects.new(f"{breed}_cage", me)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    skin = obj.modifiers.new("Skin", "SKIN")
    skin.use_smooth_shade = True
    skin.branch_smoothing = 0.5
    for v, row in zip(me.skin_vertices[0].data, sk["verts"]):
        v.radius = (max(row[4], 1.0), max(row[3], 1.0))
        v.use_root = False
    me.skin_vertices[0].data[0].use_root = True
    bpy.ops.object.modifier_apply(modifier="Skin")
    quads = sum(len(p.vertices) == 4 for p in me.polygons)
    sub = obj.modifiers.new("Subdivision", "SUBSURF")
    sub.levels = sub.render_levels = SUBSURF_LEVELS
    bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
    print("SCRATCH " + json.dumps({"breed": breed, "out": out, "verts": len(me.vertices), "faces": len(me.polygons),
                                   "non_quads": len(me.polygons) - quads}))


if __name__ == "__main__":
    main()
