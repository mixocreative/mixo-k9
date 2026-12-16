"""Take the owner's hand-retopo cage out of a handwork file (D-HANDWORK-1) as a whole, Subsurf-off cage.

The owner works on the left half with Mirror + Subdivision as a preview (handwork_file.py). The app smooths
the cage itself (src/engine/subdiv), so the export applies Mirror and DROPS Subdivision: a cage exported with
Subsurf applied would be smoothed twice in the app.

Run (headless, never on a file the owner has open unsaved; it only reads the source):
  blender -b --factory-startup <handwork>/<id>.blend --python blender/handwork_export.py -- <out_dir>
Writes <out_dir>/<id>_cage.blend (the cage only, in mm) and prints one JSON line of checks.
"""
import json
import os
import sys

import bmesh
import bpy


def find_cage():
    # TRAP: the owner's file also holds Claude's review copies (RIGGED_cage, BUILD_..., in K9_* collections); the owner's
    # own cage is the one outside those, so skip any object whose collection starts with K9_ (2026-12-17)
    cages = [o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("_cage")
             and not any(c.name.startswith("K9_") for c in o.users_collection)]
    assert len(cages) == 1, f"expected one *_cage object, found {[o.name for o in cages]}"
    return cages[0]


def export_cage(cage):
    """Apply Mirror (and any other modifier the owner added) except Subdivision; returns stats of the result."""
    for m in list(cage.modifiers):
        if m.type == "SUBSURF":
            cage["k9_subsurf"] = [m.levels, m.render_levels]   # rig_handwork.subsurf_last puts it back after the Armature
            cage.modifiers.remove(m)
    dg = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(cage.evaluated_get(dg))
    cage.modifiers.clear()
    # Generator face tags (k9_r1_piece ...) describe the cage the owner started from, not the one they rebuilt: left on,
    # mouth_from_cut reads leg faces as non-skin and finds 13 holes instead of the one mouth cut (Dachshund, 2026-12-16).
    for name in [a.name for a in mesh.attributes if a.name.startswith("k9_")]:
        mesh.attributes.remove(mesh.attributes[name])
    old = cage.data
    cage.data = mesh
    bpy.data.meshes.remove(old)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    stats = {
        "verts": len(bm.verts),
        "faces": len(bm.faces),
        "non_quads": sum(1 for f in bm.faces if len(f.verts) != 4),
        "open_edges": sum(1 for e in bm.edges if e.is_boundary),
        "centre_verts": sum(1 for v in bm.verts if abs(v.co.x) < 1e-4),
    }
    bm.free()
    # Mirror merge left both halves exactly symmetric; a cage that is not would show here as asymmetry.
    xs = [v.co.x for v in mesh.vertices]
    stats["x_span_mm"] = [round(min(xs), 2), round(max(xs), 2)]
    return stats


def main():
    out_dir = sys.argv[sys.argv.index("--") + 1]
    units = bpy.context.scene.unit_settings
    assert abs(units.scale_length - 0.001) < 1e-9, "handwork file is not in mm"
    cage = find_cage()
    stats = export_cage(cage)
    assert abs(stats["x_span_mm"][0] + stats["x_span_mm"][1]) < 0.01, f"cage not symmetric: {stats['x_span_mm']}"
    # Keep only the cage: drop everything else so the file is small and unambiguous.
    for o in list(bpy.data.objects):
        if o != cage:
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.orphans_purge(do_recursive=True)  # else the raw mesh and photos ride along (23 MB for a 2.5k-vert cage)
    os.makedirs(out_dir, exist_ok=True)
    breed_id = os.path.splitext(os.path.basename(bpy.data.filepath))[0]
    out = os.path.join(out_dir, f"{breed_id}_cage.blend")
    bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
    print("HANDWORK_EXPORT " + json.dumps({"breed": breed_id, "cage": cage.name, "out": out, **stats}))


main()
