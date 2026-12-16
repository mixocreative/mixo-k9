"""HANDWORK FILE - one job: one breed's .blend for retopologising BY HAND in Blender (D-HANDWORK-1).

  B = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"
  B -b --factory-startup --python blender/handwork_file.py -- <breed-id> [<cage.blend> [<cage object>]]
  -> .tmp/dogbuild/handwork/<id>.blend

Starts from the owner's startup.blend (mm units, lights, stage kept), adds the collection "<Breed>":
  <Breed>_cage          the cage's DOG'S-LEFT half (x >= 0; the dog's left is +X, photo_fit.LOOK_FROM) + Mirror (merge, clip) + Subdivision
                        level 2 ON (preview only: export takes the cage alone, Subdivision off). Vertex groups kept, Armature modifier off.
  <Breed> reference/    <Breed>_raw (the breed's prep-mm target, decimated to ~RAW_TRIS, wire, unselectable) and the side and front
                        photos as image empties behind the dog, opacity 0.5, the dog's height in the photo = the raw's height.
The cage comes from <id>_solved.blend (retopo_raw_dog.py, topology v3) unless a blend and object name are given (the fallback).
Traps:
  - Mirror merges only at x = 0: the half's centre-line vertices are snapped to x = 0 exactly, else the seam stays open.
  - An image empty's size is its LONGER side; offset (-0.5, -0.5) centres it, so the centre is where the mask's box is placed.
  - Decimate on a shared mesh would fail to apply: the raw is a copy (link=False) of prep-mm's target.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DOGBUILD = os.path.join(ROOT, ".tmp", "dogbuild")
PREP = os.path.join(DOGBUILD, "prep-mm.blend")
PHOTOS = os.path.join(HERE, "reference", "images")
RAW_TRIS = 120_000
OPACITY = 0.5
OWNER_EDITING = ("dachshund",)   # files the owner has opened for hand work (2026-12-16): a rebuild goes to <id>_v2.blend


def load(name, path):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def half_cage(bpy, obj):
    """Cut `obj` to the x >= 0 half (faces by centre), snap the centre line to x = 0, add Mirror then Subdivision. Edits obj in place."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().x < -1e-4], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    for v in bm.verts:
        if v.co.x < 0.05:                            # mm: the centre line, and the few quads straddling it (a +-1.8 mm cell): their far side is flattened onto it
            v.co.x = 0.0
    bm.to_mesh(obj.data)
    bm.free()
    for m in list(obj.modifiers):
        obj.modifiers.remove(m)
    mir = obj.modifiers.new("Mirror", "MIRROR")
    mir.use_axis = (True, False, False)
    mir.use_mirror_merge, mir.use_clip, mir.merge_threshold = True, True, 0.01
    sub = obj.modifiers.new("Subdivision", "SUBSURF")
    sub.levels = 2
    sub.show_viewport = True
    if obj.parent and obj.parent.type == "ARMATURE":   # the armature parent stays, its modifier is off
        am = obj.modifiers.new("Armature", "ARMATURE")
        am.object, am.show_viewport = obj.parent, False


def raw_object(bpy, name):
    """The breed's raw dog (prep-mm target, mm, true size), decimated and applied to ~RAW_TRIS triangles."""
    with bpy.data.libraries.load(PREP, link=False) as (_s, dst):
        dst.objects = [f"{name}_target"]
    raw = dst.objects[0]
    raw.name = f"{name}_raw"
    raw.parent = None
    tris = sum(len(p.vertices) - 2 for p in raw.data.polygons)
    if tris > RAW_TRIS:
        md = raw.modifiers.new("Decimate", "DECIMATE")
        md.ratio = RAW_TRIS / tris
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(raw.evaluated_get(dg))
        old = raw.data
        raw.modifiers.clear()
        raw.data = me
        bpy.data.meshes.remove(old)
    raw.display_type, raw.show_in_front = "WIRE", False
    raw.color = (0.35, 0.55, 0.9, 1)
    raw.hide_select = True
    return raw, tris


def photo_empty(bpy, breed_id, view, raw, coll):
    """Image empty of images/<id>/<view>.png behind the dog; its mask box is put on the raw's box and sized to the raw's height."""
    import mathutils
    path = os.path.join(PHOTOS, breed_id, f"{view}.png")
    data = np.load(os.path.join(PHOTOS, breed_id, "masks.npz"))
    rows, cols, _, pcol = (int(v) for v in data[view + ".shape"])
    k = cols / pcol
    mask = np.unpackbits(data[view])[:rows * cols].reshape(rows, cols).astype(bool)
    rr, cc = np.nonzero(mask)
    r0, r1, c0, c1 = rr.min() / k, rr.max() / k, cc.min() / k, cc.max() / k      # photo px
    img = bpy.data.images.load(path, check_existing=True)
    img.filepath = bpy.path.relpath(path) if bpy.data.filepath else path
    w, h = img.size
    pts = np.array([(raw.matrix_world @ v.co)[:] for v in raw.data.vertices])
    lo, hi = pts.min(0), pts.max(0)
    s = (hi[2] - lo[2]) / (r1 - r0)                                 # mm per photo px: the dog's height matches
    cz = lo[2] - s * (h / 2 - r1)
    em = bpy.data.objects.new(f"{raw.name[:-4]}_photo_{view}", None)
    em.empty_display_type, em.empty_image_depth = "IMAGE", "BACK"
    em.data = img
    em.empty_display_size = s * max(w, h)
    em.color = (1, 1, 1, OPACITY)
    em.show_empty_image_only_axis_aligned = False
    pad = 0.15 * (hi[2] - lo[2])
    if view == "side":                    # seen from +X, nose left (-Y): image right = +Y; plane behind the dog at x < min
        cy = (lo[1] + hi[1]) / 2 - s * ((c0 + c1) / 2 - w / 2)
        em.location = (lo[0] - pad, cy, cz)
        rot = mathutils.Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0)))     # columns: right -> +Y, up -> +Z, normal -> +X
    else:                                 # front, seen from -Y: image right = +X; plane behind the dog at y > max
        cx = -s * ((c0 + c1) / 2 - w / 2)
        em.location = (cx, hi[1] + pad, cz)
        rot = mathutils.Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))    # columns: right -> +X, up -> +Z, normal -> -Y
    em.rotation_euler = rot.to_euler()
    coll.objects.link(em)
    em.hide_select = True
    return em


def main(breed_id, src=None, src_obj=None):
    import bpy
    sys.argv = [sys.argv[0]]
    v2 = load("make_dog_v2", "make_dog_v2.py")
    name = v2.BREEDS[breed_id]["name"]
    bpy.ops.wm.read_homefile(filepath=os.path.join(bpy.utils.user_resource("CONFIG"), "startup.blend"), load_ui=True)
    sc = bpy.context.scene
    coll = bpy.data.collections.new(name)
    sc.collection.children.link(coll)
    ref = bpy.data.collections.new(f"{name} reference")
    coll.children.link(ref)
    src = src or os.path.join(DOGBUILD, "retopo", f"{breed_id}_solved.blend")
    src_obj = src_obj or f"{name}_retopo"
    with bpy.data.libraries.load(src, link=False) as (_s, dst):
        dst.objects = src_obj.split("+")           # the fallback: "<Breed>_r1+<Breed>_body" (head and body, joined below; the neck seam is NOT welded)
    for o in dst.objects:
        coll.objects.link(o)
    cage = dst.objects[0]
    if len(dst.objects) > 1:
        bpy.ops.object.select_all(action="DESELECT")
        for o in dst.objects:
            o.select_set(True)
        bpy.context.view_layer.objects.active = cage
        bpy.ops.object.join()
    cage.name = f"{name}_cage"
    cage.data.name = f"{name}_cage"
    half_cage(bpy, cage)
    raw, tris = raw_object(bpy, name)
    ref.objects.link(raw)
    have = np.load(os.path.join(PHOTOS, breed_id, "masks.npz")).files
    for view in [v for v in ("side", "front") if v + ".shape" in have]:   # the Greyhound has a side photo only
        photo_empty(bpy, breed_id, view, raw, ref)
    for o in bpy.data.objects:                       # nothing else of the loaded files rides along
        if not o.users_collection:
            bpy.data.objects.remove(o)
    for o in sc.objects:
        o.select_set(False)
    cage.select_set(True)
    bpy.context.view_layer.objects.active = cage
    out = os.path.join(DOGBUILD, "handwork", f"{breed_id}.blend")
    if breed_id in OWNER_EDITING and os.path.exists(out):   # the owner works in this file: never overwrite, write _v2
        out = out.replace(".blend", "_v2.blend")
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True, relative_remap=True)
    print(json.dumps({"k9": "handwork", "breed": breed_id, "cageFaces": len(cage.data.polygons), "rawTrisBefore": tris,
                      "rawTris": sum(len(p.vertices) - 2 for p in raw.data.polygons), "cageSource": os.path.basename(src)}))


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["beagle"]
    main(*a)
