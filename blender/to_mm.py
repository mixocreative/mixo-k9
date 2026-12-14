"""
TO MM - turns a dog file modelled in metres (unit scale 1.0, the old D-UNIT-1) into the millimetre file
D-UNITS-1 asks for: every mesh (its shape keys too), every armature and every object's place x1000, then
Scene > Units: Metric, Unit Scale 0.001, Length Millimeters. Saves compressed, no .blend1.

  B = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup
  B in.blend --python blender/to_mm.py -- [--out other.blend]       (default: saves over in.blend)
  B --python blender/to_mm.py -- --selftest

Traps:
  - Only the unit scale changes nothing: Blender reads 0.389 as 0.389 mm. The geometry itself is scaled.
  - A mesh with a Multires modifier is refused: its sculpted levels are stored apart from the vertices and
    would stay in metres. Convert before make_dog.py adds the Multires (it starts from a Subdivision cage).
  - A file already at 0.001 is left alone (run twice, scaled once).
"""

import sys

import bpy
from mathutils import Matrix

MM_PER_M = 1000.0


def to_mm():
    """Scales the open file to mm. Returns what was scaled: {"meshes": n, "armatures": n, "objects": n},
    or None if the file is already in mm. Raises RuntimeError on a Multires mesh (nothing changed)."""
    units = bpy.context.scene.unit_settings
    if abs(units.scale_length - 0.001) < 1e-9:
        return None
    sculpted = [o.name for o in bpy.data.objects if o.type == "MESH" and any(m.type == "MULTIRES" for m in o.modifiers)]
    if sculpted:
        raise RuntimeError(f"Multires on {sculpted}: its levels would stay in metres. Nothing was changed.")
    grow = Matrix.Scale(MM_PER_M, 4)
    for mesh in bpy.data.meshes:
        mesh.transform(grow, shape_keys=True)
    for arm in bpy.data.armatures:
        arm.transform(grow)
    for obj in bpy.data.objects:
        obj.location *= MM_PER_M
        inverse = obj.matrix_parent_inverse.copy()
        inverse.translation *= MM_PER_M
        obj.matrix_parent_inverse = inverse
        if obj.type == "CAMERA":
            obj.data.ortho_scale *= MM_PER_M
            obj.data.clip_start *= MM_PER_M
            obj.data.clip_end *= MM_PER_M
    for scene in bpy.data.scenes:
        u = scene.unit_settings
        u.system, u.scale_length, u.length_unit = "METRIC", 0.001, "MILLIMETERS"
    return {"meshes": len(bpy.data.meshes), "armatures": len(bpy.data.armatures), "objects": len(bpy.data.objects)}


def selftest():
    bpy.ops.mesh.primitive_cube_add(size=0.2)
    cube = bpy.context.object
    cube.shape_key_add(name="Basis")
    cube.shape_key_add(name="up").data[0].co.z += 0.01
    bpy.ops.object.armature_add(location=(0, 0, 0.5))
    rig = bpy.context.object
    assert to_mm(), "a metre file is converted"
    bpy.context.view_layer.update()
    assert abs(cube.dimensions.x - 200) < 1e-3, f"a 0.2 m cube is 200 units: {cube.dimensions.x}"
    keys = cube.data.shape_keys.key_blocks
    assert abs((keys["up"].data[0].co.z - keys["Basis"].data[0].co.z) - 10) < 1e-3, "a shape key move is scaled too"
    assert abs(rig.location.z - 500) < 1e-3 and abs(rig.data.bones[0].length - 1000) < 1e-2, "armature place and bones scaled"
    assert to_mm() is None, "a mm file is left alone"
    cube.modifiers.new("m", "MULTIRES")
    bpy.context.scene.unit_settings.scale_length = 1.0
    try:
        to_mm()
        raise AssertionError("a Multires mesh is refused")
    except RuntimeError:
        pass
    print("to_mm selftest ok")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--selftest" in args:
        selftest()
        sys.exit(0)
    done = to_mm()
    print({"k9": "to-mm", "scaled": done})
    bpy.context.preferences.filepaths.save_version = 0
    out = args[args.index("--out") + 1] if "--out" in args else bpy.data.filepath
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
