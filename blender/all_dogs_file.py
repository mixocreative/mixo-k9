"""Puts every finished dog into ONE .blend for the owner's mouth cut (D-MOUTH-1): each breed's collection
appended side by side along X, the reference targets left out. Each breed's collection records its X offset
(`k9_offset_x`, mm) so the cut can be shifted back before blender/mouth_from_cut.py runs on it.

Run: blender -b --factory-startup --python blender/all_dogs_file.py -- <out.blend> <src.blend>:<Breed> ...
Re-run with every finished breed to rebuild the file; it never edits the sources (a copy of an earlier all-dogs file may be a
source: its collections' offsets add up). D-CUT-FIRST: a cut-ready breed comes from `retopo_face.py --cut-ready`'s file, its
head `<Breed>_r1` (the loops, no eyes); a breed finished in the old order brings its `<Breed>_r2` head (eyes and lids)."""
import sys
import bpy

GAP_MM = 150.0  # space between dogs, so a selection on one never reaches its neighbour

args = sys.argv[sys.argv.index("--") + 1:]
out, sources = args[0], args[1:]
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)

x = 0.0
for spec in sources:
    path, breed = spec.rsplit(":", 1)
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.collections = [breed]
    coll = dst.collections[0]
    assert coll is not None, f"{path} has no collection named {breed!r}"
    bpy.context.scene.collection.children.link(coll)
    bpy.context.view_layer.update()   # a saved file's matrix_world can be stale (moved, not re-evaluated): measure the real place
    objs = list(coll.all_objects)
    lo = min(o.matrix_world.translation.x - o.dimensions.x / 2 for o in objs if o.type == "MESH")
    hi = max(o.matrix_world.translation.x + o.dimensions.x / 2 for o in objs if o.type == "MESH")
    shift = x - lo
    for o in objs:
        if o.parent is None:  # children follow their parent
            o.location.x += shift
    coll["k9_offset_x"] = coll.get("k9_offset_x", 0.0) + shift   # a source that is itself an all-dogs file was shifted already
    x += (hi - lo) + GAP_MM
    print(f"placed {breed}: shift {shift:.1f} mm")

bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=out)
print("saved", out)
