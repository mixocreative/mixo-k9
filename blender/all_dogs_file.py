"""Puts every finished dog into ONE .blend for the owner's mouth cut (D-MOUTH-1): each breed's collection
appended side by side along X, the reference targets left out. Each breed's collection records its X offset
(`k9_offset_x`, mm) so the cut can be shifted back before blender/mouth_from_cut.py runs on it.

Run: blender -b --factory-startup --python blender/all_dogs_file.py -- <out.blend> <src.blend>:<Breed> ...
The file starts from the OWNER'S startup.blend (user config), never the factory scene: units (mm, scale 0.001), view
clip, lights and stage collections all come from it (owner, 2026-12-16: "comply to all settings to my startup file,
always"). The dogs go under one collection, DOGS; nothing of the startup is removed.
Re-run with every finished breed to rebuild the file; it never edits the sources (a copy of an earlier all-dogs file may be a
source: its collections' offsets add up). D-CUT-FIRST: a cut-ready breed comes from `retopo_face.py --cut-ready`'s file, its
head `<Breed>_r1` (the loops, no eyes); a breed finished in the old order brings its `<Breed>_r2` head (eyes and lids)."""
import os
import sys
import bpy

GAP_MM = 150.0  # space between dogs, so a selection on one never reaches its neighbour

args = sys.argv[sys.argv.index("--") + 1:]
out, sources = args[0], args[1:]
STARTUP = os.path.join(bpy.utils.user_resource("CONFIG"), "startup.blend")
assert os.path.isfile(STARTUP), f"owner's startup file missing: {STARTUP}"
bpy.ops.wm.read_homefile(filepath=STARTUP, load_ui=True)
dogs = bpy.data.collections.new("DOGS")
bpy.context.scene.collection.children.link(dogs)

x = 0.0
for spec in sources:
    path, breed = spec.rsplit(":", 1)
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.collections = [breed]
    coll = dst.collections[0]
    assert coll is not None, f"{path} has no collection named {breed!r}"
    dogs.children.link(coll)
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
def show_cut_mesh_only():
    """Each collection holds the old make_dog_v2 dog (`_body`, own ears), the rig and one or two whole new dogs
    (`_r1`, `_r2`); shown together they stack two pairs of ears. Show only the newest one, the one the owner cuts.
    The rest stay in the file: mouth_from_cut and package_r_dog read them."""
    for coll in dogs.children:
        objs = {o.name: o for o in coll.all_objects}
        name = coll.name
        cut = objs.get(f"{name}_r2") or objs.get(f"{name}_r1")
        for o in objs.values():
            o.hide_set(o is not cut)
        coll["k9_cut_object"] = cut.name if cut else ""


show_cut_mesh_only()
units = bpy.context.scene.unit_settings   # from the startup; the dogs are 1 unit = 1 mm (D-UNITS-1)
assert abs(units.scale_length - 0.001) < 1e-9 and units.length_unit == "MILLIMETERS", "startup is not in mm"
bpy.ops.wm.save_as_mainfile(filepath=out)
print("saved", out)
