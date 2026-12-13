"""
PLACEHOLDER LABRADOR (draft sculpt) - a scripted adult Labrador Retriever so the mixo-k9 pipeline
can run end to end before the owner's own sculpt exists. It aims to look like the breed, but IT IS
NOT THE APPROVED LABRADOR: nobody signed off its anatomy, weights or colours. Everything it makes
is tagged k9_placeholder = True and named *_PLACEHOLDER_*; replace the whole of blender/placeholder/
when the real breed exists.

The measurements and the pure geometry are in labrador_anatomy.py (read that to change the dog);
this file is the Blender side: remesh to one solid, fit the rig, skin, morphs, regions, renders.

Build (writes dogs.blend, k9_out/labrador/detail.glb, labrador.placeholder.json, preview.png and
renders/*.png, all next to this file):
  "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup \
      --python blender/placeholder/make_placeholder_labrador.py
Look only (mesh and renders into a folder, nothing saved or exported; the fast loop for shape work):
  ... --python blender/placeholder/make_placeholder_labrador.py -- --shape C:/some/folder
Verify (fresh Blender, re-imports the GLB, prints one JSON line, exits non-zero on failure):
  ... --python blender/placeholder/make_placeholder_labrador.py -- --verify

The rig, Check and Export are the K9 panel's own code (blender/k9_panel.py), imported, never
copied: the placeholder goes through exactly the door a real dog will.
Same frame as the panel: metres, Z up, nose to -Y, left = +X, paws on Z = 0.

Debt: this file is past 600 lines. Its next cut is the studio and render_views (they need nothing
of the dog but an object to look at); take it when a second script wants the same renders.
"""

import importlib.util
import json
import math
import os
import shutil
import struct
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True   # no __pycache__ left in the repo


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)   # __name__ is not "__main__", so nothing registers and no CLI runs
    return module


k9 = load("k9_panel", os.path.join(HERE, "..", "k9_panel.py"))
anatomy = load("labrador_anatomy", os.path.join(HERE, "labrador_anatomy.py"))

BREED = "Labrador"            # the collection name decides the export folder; the tag says placeholder
BODY = "Labrador_PLACEHOLDER_body"
TAG = "k9_placeholder"
BLEND = os.path.join(HERE, "dogs.blend")
GLB = os.path.join(HERE, "k9_out", "labrador", "detail.glb")
INFO = os.path.join(HERE, "labrador.placeholder.json")
PREVIEW = os.path.join(HERE, "preview.png")
RENDERS = os.path.join(HERE, "renders")

WITHERS_M = 0.57              # breed standard, adult male
VOXEL_M = 0.003               # remesh cell: fine enough for lips and nostrils; ears and tail tip stay over two cells thick
FACE_Y = -0.42                # ahead of this (eyes to nose) the mesh is not thinned
KEEP = 0.30                   # then Decimate keeps this share of the triangles, spending them where the form turns
MAX_INFLUENCES = 4            # glTF's JOINTS_0 carries four
TRIANGLES = (60000, 120000)

# Fit morph names: look-0.1.0.json is still a stub with no ids, so these are this file's
# proposal (kebab ids like the catalogue, "min"/"max" as spec 04B applyFit names the pair).
FIT = {
    "build":         ("fit.build.min", "fit.build.max"),
    "leg-length":    ("fit.leg-length.min", "fit.leg-length.max"),
    "muzzle-length": ("fit.muzzle-length.min", "fit.muzzle-length.max"),
    "body-length":   ("fit.body-length.min", "fit.body-length.max"),   # D-PARTS-1: normal <-> long-backed
}
# Region masks as vertex groups "region.<id>". The prefix keeps them apart from bone groups,
# which is what makes them safe to leave out of weight normalisation. `body` and `belly` are
# named by the spec (Gate B) and the `*-own` masks by D-PARTS-1; the rest fall out of the bone
# weights for free.
REGION_BONES = {
    "head": ("head", "snout", "jaw", "tongue", "eye"),
    "ear.L": ("ear.01.L", "ear.02.L", "ear.03.L"), "ear.R": ("ear.01.R", "ear.02.R", "ear.03.R"),
    "tail": ("tail",),
    "legs": ("upper_arm", "forearm", "front_pa", "shin", "hind_pa"),
}
TRUNK_BONES = ("pelvis", "spine", "neck", "scapula", "thigh")

COAT, BELLY, DARK = "#d2b27c", "#e8d6ad", "#17120f"   # a yellow Labrador; placeholder colours, nobody's coat chart


# ----------------------------------------------------------------------------------------
# Shape: anatomy lofts -> voxel remesh (one solid) -> details -> remesh -> sculpt.
# ----------------------------------------------------------------------------------------
def parts_mesh(parts, name):
    verts, faces, at = [], [], 0
    for v, f in parts:
        verts.append(v)
        faces += [[i + at for i in face] for face in f]
        at += len(v)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(np.concatenate(verts), [], faces)
    return mesh


def modified(coll, mesh, add_modifiers):
    """A new mesh: `mesh` with the modifiers `add_modifiers(obj)` creates applied. `mesh` is removed."""
    src = bpy.data.objects.new("k9_tmp", mesh)
    coll.objects.link(src)
    add_modifiers(src)
    out = bpy.data.meshes.new_from_object(src.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(src)
    bpy.data.meshes.remove(mesh)
    return out


def remeshed(coll, meshes, smooth_iterations):
    """The union of closed meshes as one watertight skin. The voxel remesh is what joins the
    overlapping lofts; the smooth takes the crease out of each join."""
    bm = bmesh.new()
    for mesh in meshes:
        bm.from_mesh(mesh)
    joined = bpy.data.meshes.new("k9_join")
    bm.to_mesh(joined)
    bm.free()
    for mesh in meshes:
        bpy.data.meshes.remove(mesh)

    def add(obj):
        remesh = obj.modifiers.new("Remesh", "REMESH")
        remesh.mode, remesh.voxel_size, remesh.adaptivity = "VOXEL", VOXEL_M, 0.0
        smooth = obj.modifiers.new("Smooth", "SMOOTH")
        smooth.factor, smooth.iterations = 0.5, smooth_iterations
    return modified(coll, joined, add)


def drop_inner_shells(mesh):
    """Keep the outer skin only. Where a flap closes against the body (the ear root on the skull) the
    remesh seals a pocket of air inside: a second shell, which a slicer reads as a hollow."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    seen, shells = set(), []
    for start in bm.verts:
        if start in seen:
            continue
        shell, stack = [], [start]
        seen.add(start)
        while stack:
            v = stack.pop()
            shell.append(v)
            for e in v.link_edges:
                u = e.other_vert(v)
                if u not in seen:
                    seen.add(u)
                    stack.append(u)
        shells.append(shell)
    shells.sort(key=len)
    bmesh.ops.delete(bm, geom=[v for shell in shells[:-1] for v in shell], context="VERTS")
    bm.to_mesh(mesh)
    bm.free()
    return len(shells) - 1


def build_body(coll):
    base = remeshed(coll, [parts_mesh(anatomy.base_parts(), "base")], 10)
    co = coords(base)
    eyeball = anatomy.carve_base(co, coords(base, "normal"))
    base.vertices.foreach_set("co", co.ravel())
    mesh = remeshed(coll, [base, parts_mesh(anatomy.detail_parts(eyeball), "details")], 2)
    drop_inner_shells(mesh)
    co = coords(mesh)
    anatomy.sculpt(co, coords(mesh, "normal"))
    mesh.vertices.foreach_set("co", co.ravel())
    mesh.update()

    def thin(obj):
        # The face keeps its full density: eyes, nostrils and lips are only a few cells wide.
        rest = obj.vertex_groups.new(name="thin_here")
        rest.add([int(i) for i in np.nonzero(co[:, 1] > FACE_Y)[0]], 1.0, "REPLACE")
        decimate = obj.modifiers.new("Decimate", "DECIMATE")
        decimate.ratio, decimate.vertex_group, decimate.vertex_group_factor = KEEP, rest.name, 10.0
        smooth = obj.modifiers.new("Smooth", "SMOOTH")       # takes the brush chatter off the creases
        smooth.factor, smooth.iterations = 0.5, 1
    mesh = modified(coll, mesh, thin)
    mesh.name = BODY
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))   # flat shading would split verts in the GLB
    body = bpy.data.objects.new(BODY, mesh)
    body["k9_eyeball"] = [float(x) for x in eyeball]   # the colouring needs to know where the ball ended up
    coll.objects.link(body)
    return body


def fit_rig(rig):
    """Move the dog's copy of the master rig into this anatomy's joints. Names and parents are
    the master's (Check compares them); only positions change, which is what a dog's own rig is for."""
    with k9.edit_bones(rig) as bones:
        for name, _, _, _ in k9.expand_bone_table():           # parents first, as the table promises
            left = name[:-2] + ".L" if name.endswith(".R") else name
            flip = Vector((-1, 1, 1)) if name.endswith(".R") else Vector((1, 1, 1))
            bone = bones[name]
            bone.head, bone.tail = (Vector(p) * flip for p in anatomy.JOINTS[left])
            bone.align_roll(Vector((0, -1, 0)) if abs(bone.y_axis.z) > 0.9 else Vector((0, 0, 1)))   # the panel's roll rule


def coords(mesh, attr="co"):
    out = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get(attr, out)
    return out.reshape(-1, 3)


withers_height = anatomy.withers_height


# ----------------------------------------------------------------------------------------
# Skin: Blender's automatic weights, then the two things the package contract needs that
# bone heat does not promise - every bone has some influence, every vertex sums to 1.
# ----------------------------------------------------------------------------------------
def skin(body, rig):
    layer = bpy.context.view_layer
    layer.update()
    for obj in layer.objects:
        obj.select_set(False)
    body.select_set(True)
    rig.select_set(True)
    layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")

    bones = [b.name for b in rig.data.bones if b.name != "root"]   # root is the ground handle, it skins nothing
    co = coords(body.data)
    w = np.zeros((len(co), len(bones)), dtype=np.float64)
    column = {body.vertex_groups[n].index: i for i, n in enumerate(bones) if n in body.vertex_groups}
    for v in body.data.vertices:
        for g in v.groups:
            if g.group in column:
                w[v.index, column[g.group]] = g.weight
    if (w.sum(axis=1) <= 0).any():
        raise RuntimeError(f"automatic weights left {(w.sum(axis=1) <= 0).sum()} vertices unweighted (bone heat failed)")
    w /= w.sum(axis=1, keepdims=True)

    # Bone heat gives nothing to a bone that is nearest to no surface (tongue, eyes, eyelids
    # inside a closed head). The contract is "every bone has influence" (D-RIG-2), so give
    # each starved bone the skin nearest to it. Placeholder weights, not anatomy.
    starved = []
    for i, name in enumerate(bones):
        if w[:, i].max() >= 0.2:
            continue
        starved.append(name)
        bone = rig.data.bones[name]
        a, ab = np.array(bone.head_local), np.array(bone.tail_local - bone.head_local)
        t = np.clip((co - a) @ ab / (ab @ ab), 0, 1)
        dist = np.linalg.norm(co - (a + t[:, None] * ab), axis=1)
        reach = max(np.sort(dist)[40], 1e-6)                # the 40 nearest vertices
        w[:, i] = np.maximum(w[:, i], 0.6 * np.clip(1 - dist / reach, 0, 1))
    # Bone heat cannot know where the mouth is: it smears the jaw over the upper lip. Under the
    # lip line and ahead of the hinge the skin is the jaw's; above it, never.
    jaw = bones.index("jaw")
    ahead = np.clip((anatomy.JOINTS["jaw"][0][1] - 0.03 - co[:, 1]) / 0.05, 0, 1) * (co[:, 2] > 0.55)
    want = ahead * np.clip((anatomy.lip_z(co[:, 1]) - co[:, 2]) / 0.006 + 0.5, 0, 1)
    rest = w.copy()
    rest[:, jaw] = 0
    muzzle = (ahead > 0) & (rest.sum(axis=1) > 0)
    w[muzzle] = rest[muzzle] / rest[muzzle].sum(axis=1, keepdims=True) * (1 - want[muzzle, None])
    w[muzzle, jaw] = want[muzzle]
    drop = np.argsort(w, axis=1)[:, :-MAX_INFLUENCES]
    np.put_along_axis(w, drop, 0.0, axis=1)
    w /= w.sum(axis=1, keepdims=True)

    for group in list(body.vertex_groups):
        body.vertex_groups.remove(group)
    for i, name in enumerate(bones):
        group = body.vertex_groups.new(name=name)
        for v in np.nonzero(w[:, i])[0]:
            group.add([int(v)], float(w[v, i]), "REPLACE")
    return bones, w, starved


# ----------------------------------------------------------------------------------------
# Fit morphs (spec 04B). Each is a function of position, so the same function gives the
# joint offsets the manifest's `fit` field needs. All continuous: the surface stays closed.
# ----------------------------------------------------------------------------------------
LEG_TOP_Z, MUZZLE_BACK_Y = 0.275, -0.470
BACK_Y = (-0.12, 0.14)       # the back between the shoulders and the hips: what a long-backed dog has more of


def fit_legs(p, k):      # stretch everything under the chest, lift everything above it
    out = p.copy()
    out[:, 2] = np.where(p[:, 2] < LEG_TOP_Z, p[:, 2] * (1 + k), p[:, 2] + k * LEG_TOP_Z)
    return out


def fit_muzzle(p, k):    # stretch what is in front of the eyes
    out = p.copy()
    front = p[:, 1] < MUZZLE_BACK_Y
    out[front, 1] = MUZZLE_BACK_Y + (p[front, 1] - MUZZLE_BACK_Y) * (1 + k)
    return out


def fit_back(p, k):      # stretch the back about its middle; the front end and the rear end ride along
    out = p.copy()
    mid, half = sum(BACK_Y) / 2, (BACK_Y[1] - BACK_Y[0]) / 2
    out[:, 1] = p[:, 1] + k * np.clip(p[:, 1] - mid, -half, half)
    return out


def add_fit_morphs(body, rig, bones, w):
    mesh = body.data
    co, normal = coords(mesh), coords(mesh, "normal")
    trunk = w[:, [i for i, n in enumerate(bones) if n.startswith(TRUNK_BONES)]].sum(axis=1)
    thicken = lambda p, metres: p + normal * (metres * (0.35 + 0.65 * trunk))[:, None]
    morphs = {
        FIT["build"][0]: lambda p: thicken(p, -0.008), FIT["build"][1]: lambda p: thicken(p, 0.014),
        FIT["leg-length"][0]: lambda p: fit_legs(p, -0.15), FIT["leg-length"][1]: lambda p: fit_legs(p, 0.15),
        FIT["muzzle-length"][0]: lambda p: fit_muzzle(p, -0.25), FIT["muzzle-length"][1]: lambda p: fit_muzzle(p, 0.25),
        FIT["body-length"][0]: lambda p: fit_back(p, -0.10), FIT["body-length"][1]: lambda p: fit_back(p, 0.25),
    }
    heads = np.array([rig.data.bones[n].head_local for n in bones], dtype=np.float32)
    body.shape_key_add(name="Basis")
    offsets = {}
    for name, fn in morphs.items():
        key = body.shape_key_add(name=name)
        key.data.foreach_set("co", fn(co).astype(np.float32).ravel())
        # Trap: Blender 5 gives a new shape key value 1.0, and the glTF exporter writes the values
        # as the mesh's default morph weights - the dog would load with every fit at full.
        key.value = 0.0
        # Build moves skin along its normal, which a joint does not have: its offsets are zero.
        moved = np.zeros_like(heads) if ".build." in name else fn(heads) - heads
        offsets[name] = {n: [round(float(x), 6) for x in d] for n, d in zip(bones, moved) if np.abs(d).max() > 1e-9}
    return offsets


def add_regions_and_colour(body, bones, w):
    mesh = body.data
    co, normal = coords(mesh), coords(mesh, "normal")
    of = lambda prefixes: w[:, [i for i, n in enumerate(bones) if n.startswith(prefixes)]].sum(axis=1)
    masks = {"body": np.ones(len(co)),
             # soft: how much the skin faces the ground, on the trunk only
             "belly": np.clip(-normal[:, 2] / 0.7, 0, 1) * np.clip(of(TRUNK_BONES) * 1.5, 0, 1)}
    masks.update({region: of(prefixes) for region, prefixes in REGION_BONES.items()})
    masks.update(anatomy.own_masks(co))
    for region, mask in masks.items():
        group = body.vertex_groups.new(name="region." + region)
        for v in np.nonzero(mask > 1e-3)[0]:
            group.add([int(v)], float(mask[v]), "REPLACE")

    # One material; the colours ride on a per-vertex attribute so the GLB stays one
    # primitive (a second material would cut the watertight surface in two).
    linear = lambda h: np.array([((int(h[i:i + 2], 16) / 255 + 0.055) / 1.055) ** 2.4 for i in (1, 3, 5)])
    rgb = linear(COAT) + (linear(BELLY) - linear(COAT)) * masks["belly"][:, None]
    eye = np.array(body["k9_eyeball"])
    ball = np.full(3, anatomy.EYE_R + 0.0012)
    spots = [(anatomy.NOSE, np.array(anatomy.NOSE_R) + 0.002, 1.0)]
    spots += [(eye * (s, 1, 1), radii, strength) for s in (1, -1) for radii, strength in ((ball * 1.25, 0.7), (ball, 1.0))]
    for centre, radii, strength in spots:   # nose leather, eye rims, eyes; a soft edge, a hard one shows every triangle
        dark = np.clip((1.1 - np.linalg.norm((co - np.array(centre)) / radii, axis=1)) / 0.12, 0, 1)[:, None] * strength
        rgb = rgb + (linear(DARK) - rgb) * dark
    attr = mesh.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    attr.data.foreach_set("color", np.hstack([rgb, np.ones((len(co), 1))]).astype(np.float32).ravel())
    mat = bpy.data.materials.new("K9_PLACEHOLDER_coat")
    mat[TAG] = True
    nodes = mat.node_tree.nodes
    shader = nodes["Principled BSDF"]
    shader.inputs["Roughness"].default_value = 0.72
    colour = nodes.new("ShaderNodeVertexColor")
    colour.layer_name = "Col"
    mat.node_tree.links.new(colour.outputs["Color"], shader.inputs["Base Color"])
    mesh.materials.append(mat)
    return sorted(masks)


# ----------------------------------------------------------------------------------------
# Renders: the quality loop. A soft studio, the coat material, the views a judge walks round.
# ----------------------------------------------------------------------------------------
VIEWS = {   # name: (camera position, look-at point, lens mm)
    "side": ((3.4, 0.03, 0.42), (0, 0.03, 0.37), 85),
    "front": ((0, -3.4, 0.50), (0, 0, 0.38), 85),
    "front34": ((1.9, -2.6, 0.85), (0, 0.0, 0.36), 85),
    "back34": ((2.0, 2.7, 0.90), (0, 0.02, 0.36), 85),
    "top": ((0.001, 0.03, 4.6), (0, 0.03, 0.3), 85),
    "head": ((0.75, -1.45, 0.76), (0, -0.44, 0.645), 150),
    "head_side": ((1.6, -0.45, 0.65), (0, -0.45, 0.645), 150),
    "head_front": ((0, -2.0, 0.68), (0, -0.46, 0.645), 150),
}


def studio():
    scene = bpy.context.scene
    engines = {e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
    scene.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x, scene.render.resolution_y = 1000, 750
    scene.render.image_settings.color_mode, scene.render.image_settings.compression = "RGB", 100   # small files in git
    scene.view_settings.view_transform = "Standard"
    world = scene.world or bpy.data.worlds.new("studio")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.62, 0.64, 0.66, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.55
    floor = bpy.data.objects.new("studio_floor", bpy.data.meshes.new("studio_floor"))
    floor.data.from_pydata([(-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)], [], [[0, 1, 2, 3]])
    mat = bpy.data.materials.new("studio_floor")
    mat.use_nodes = True
    mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.42, 0.44, 0.46, 1)
    mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
    floor.data.materials.append(mat)
    scene.collection.objects.link(floor)
    cam = bpy.data.objects.new("studio_cam", bpy.data.cameras.new("studio_cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    lights = []
    for name, watts, size in (("key", 150, 2.5), ("fill", 45, 4.0), ("rim", 110, 2.0)):
        light = bpy.data.objects.new("studio_" + name, bpy.data.lights.new("studio_" + name, "AREA"))
        light.data.energy, light.data.size = watts, size
        scene.collection.objects.link(light)
        lights.append(light)
    return cam, lights


def aim(obj, at, target):
    obj.location = at
    obj.rotation_euler = (Vector(target) - Vector(at)).to_track_quat("-Z", "Y").to_euler()


def render_views(folder, names=VIEWS, suffix="", rig=None):
    """One PNG per view. The lights turn with the camera so every view is lit the same way."""
    cam, lights = rig or studio()
    os.makedirs(folder, exist_ok=True)
    for name in names:
        at, target, lens = VIEWS[name]
        cam.data.lens = lens
        aim(cam, at, target)
        away = (Vector(at) - Vector(target)).normalized()
        sideways = Vector((0, 0, 1)).cross(away).normalized() if abs(away.z) < 0.95 else Vector((1, 0, 0))
        for light, (across, up, back) in zip(lights, ((1.6, 2.2, 2.2), (-2.4, 0.8, 2.0), (-1.2, 2.0, -2.6))):
            aim(light, Vector(target) + sideways * across + Vector((0, 0, up)) + away * back, target)
        bpy.context.scene.render.filepath = os.path.join(folder, name + suffix + ".png")
        bpy.ops.render.render(write_still=True)
    return cam, lights


def tri_count(mesh):
    return sum(len(p.vertices) - 2 for p in mesh.polygons)


def start_dog():
    units = bpy.context.scene.unit_settings
    units.system, units.scale_length, units.length_unit = "METRIC", 1.0, "MILLIMETERS"   # D-UNIT-1
    for obj in list(bpy.data.objects):          # factory cube, light, camera
        bpy.data.objects.remove(obj)
    k9.create_master()
    coll = k9.new_dog(BREED)
    rig = k9.dog_rig(coll)
    fit_rig(rig)
    body = build_body(coll)
    co = coords(body.data)
    height = withers_height(co)
    assert abs(height - WITHERS_M) < 0.01, f"withers at {height:.3f} m, want {WITHERS_M}"
    assert abs(co[:, 2].min()) < 0.004, f"paws at z = {co[:, 2].min():.4f}, want 0"
    return coll, rig, body, co, height


def shape_only(folder):
    """The look loop: build the skin, colour it, render it. No skinning, nothing saved."""
    coll, rig, body, co, height = start_dog()
    add_regions_and_colour(body, [], np.zeros((len(co), 0)))
    rig.hide_render = True
    render_views(folder)
    size = co.max(axis=0) - co.min(axis=0)
    print(json.dumps({"k9": "placeholder-shape", "triangles": tri_count(body.data), "withersM": round(height, 4),
                      "sizeM": [round(float(x), 4) for x in size]}))
    return True


def build():
    coll, rig, body, co, height = start_dog()
    bones, w, starved = skin(body, rig)
    offsets = add_fit_morphs(body, rig, bones, w)
    regions = add_regions_and_colour(body, bones, w)
    for thing in (coll, rig, rig.data, body, body.data):
        thing[TAG] = True

    bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
    problems = k9.check_dog(coll)
    report = k9.export_dogs([coll], os.path.dirname(os.path.dirname(GLB)))
    info = {
        "k9_placeholder": True,
        "note": "Scripted draft Labrador made by make_placeholder_labrador.py. Not the owner's sculpt; nothing here is approved.",
        "blender": bpy.app.version_string, "breed": BREED, "mesh": BODY, "voxelM": VOXEL_M,
        "triangles": tri_count(body.data), "vertices": len(body.data.vertices), "bones": len(rig.data.bones),
        "withersM": round(height, 4),
        "restBoundsM": [round(float(x), 4) for x in co.max(axis=0) - co.min(axis=0)],
        "fit": {control: {"min": lo, "max": hi, "jointOffsetsM": {lo: offsets[lo], hi: offsets[hi]}}
                for control, (lo, hi) in FIT.items()},
        "regions": regions, "regionGroupPrefix": "region.",
        "skin": {"maxInfluences": MAX_INFLUENCES, "unskinnedBones": ["root"],
                 "bonesGivenNearestSkin": starved},
        "check": problems, "exported": report["ok"],
    }
    with open(INFO, "w", encoding="utf-8") as f:
        json.dump(info, f, indent=1)

    # After the save: the studio is not part of dogs.blend. Rest views, then the jaw a few
    # degrees open and each fit morph at full, so a person can see the skin and the morphs behave.
    rig.hide_render = True
    studio_rig = render_views(RENDERS)
    shutil.copyfile(os.path.join(RENDERS, "front34.png"), PREVIEW)
    rig.pose.bones["jaw"].rotation_mode = "XYZ"
    rig.pose.bones["jaw"].rotation_euler.x = math.radians(-10)
    render_views(RENDERS, ("head", "head_side"), "_jaw_open", studio_rig)
    rig.pose.bones["jaw"].rotation_euler.x = 0
    for name in ("fit.build.max", "fit.leg-length.max", "fit.muzzle-length.max", "fit.body-length.max"):
        body.data.shape_keys.key_blocks[name].value = 1.0
        render_views(RENDERS, ("side",), "_" + name.replace(".", "-"), studio_rig)
        body.data.shape_keys.key_blocks[name].value = 0.0
    print(json.dumps({"k9": "placeholder-build", "ok": report["ok"] and not k9.errors_of(problems),
                      "triangles": info["triangles"], "withersM": info["withersM"],
                      "starved": starved, "check": problems}))
    return report["ok"]


# ----------------------------------------------------------------------------------------
# Verify: a fresh Blender reads the GLB back. Nothing here trusts what build() believed.
# ----------------------------------------------------------------------------------------
def verify():
    with open(GLB, "rb") as f:
        f.seek(12)
        length, _ = struct.unpack("<II", f.read(8))
        gltf = json.loads(f.read(length))
    prim = gltf["meshes"][0]["primitives"]
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    bpy.ops.import_scene.gltf(filepath=GLB)   # merge_vertices stays off: a split vertex must show as a hole
    bpy.context.view_layer.update()
    rigs = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature()]
    out, fails = {"k9": "placeholder-verify", "glbBytes": os.path.getsize(GLB)}, []

    def want(name, ok, value):
        out[name] = value
        if not ok:
            fails.append(name)

    names = [b[0] for b in k9.expand_bone_table()]
    got = {b.name for r in rigs for b in r.data.bones}
    want("bones", len(rigs) == 1 and got == set(names), len(got))
    want("skinJoints", len(gltf["skins"]) == 1 and len(gltf["skins"][0]["joints"]) == len(names), len(gltf["skins"][0]["joints"]))
    want("meshes", len(meshes) == 1 and len(prim) == 1, [len(meshes), len(prim)])
    if not fails:
        body = meshes[0]
        mesh = body.data
        keys = [k.name for k in mesh.shape_keys.key_blocks] if mesh.shape_keys else []
        fit = [n for pair in FIT.values() for n in pair]
        moved = {k: round(float(np.abs(np.array([d.co for d in mesh.shape_keys.key_blocks[k].data]) - coords(mesh)).max()), 4)
                 for k in fit if k in keys}
        want("shapeKeys", all(moved.get(k, 0) > 0.003 for k in fit), moved)
        want("glbAttributes", {"JOINTS_0", "WEIGHTS_0", "POSITION", "NORMAL"} <= set(prim[0]["attributes"])
             and len(prim[0].get("targets", [])) == len(fit), sorted(prim[0]["attributes"]))
        # The rest dog must load with no fit applied: glTF default morph weights all 0.
        defaults = gltf["meshes"][0].get("weights", []) + [x for n in gltf["nodes"] for x in n.get("weights", [])]
        want("morphDefaultWeights", not any(defaults), defaults)

        bm = bmesh.new()
        bm.from_mesh(mesh)
        edges = {"boundary": sum(e.is_boundary for e in bm.edges),
                 "nonManifold": sum(not e.is_manifold and not e.is_boundary for e in bm.edges),
                 "flipped": sum(e.is_manifold and not e.is_contiguous for e in bm.edges),
                 "nonManifoldVerts": sum(not v.is_manifold for v in bm.verts)}
        shells, volume = 0, bm.calc_volume()
        seen = set()
        for v in bm.verts:
            if v.index not in seen:
                shells += 1
                stack = [v]
                while stack:
                    for e in stack.pop().link_edges:
                        for u in e.verts:
                            if u.index not in seen:
                                seen.add(u.index)
                                stack.append(u)
        bm.free()
        want("watertight", not any(edges.values()), edges)
        want("shells", shells == 1, shells)
        want("volumeLitres", volume > 0, round(volume * 1000, 2))
        want("triangles", TRIANGLES[0] <= tri_count(mesh) <= TRIANGLES[1], tri_count(mesh))
        out["vertices"] = len(mesh.vertices)

        index = {g.index: g.name for g in body.vertex_groups}
        sums, counts, top = [], [], {}
        for v in mesh.vertices:
            ws = [(index[g.group], g.weight) for g in v.groups if g.weight > 0]
            sums.append(sum(x for _, x in ws))
            counts.append(len(ws))
            for n, x in ws:
                top[n] = max(top.get(n, 0), x)
        want("weightsNormalised", max(abs(s - 1) for s in sums) < 1e-3, [round(min(sums), 5), round(max(sums), 5)])
        want("maxInfluences", max(counts) <= MAX_INFLUENCES, max(counts))
        weak = sorted(n for n in names if n != "root" and top.get(n, 0) < 0.05)
        want("everyBoneHasInfluence", not weak, weak or "all 49 non-root bones")
        out["faceBoneMaxWeight"] = {n: round(top.get(n, 0), 3) for n in names
                                    if n.startswith(("jaw", "tongue", "eye", "ear")) and not n.endswith(".R")}

        world = np.array([body.matrix_world @ v.co for v in mesh.vertices])
        size = world.max(axis=0) - world.min(axis=0)
        want("withersM", abs(withers_height(world) - WITHERS_M) < 0.01, round(withers_height(world), 4))
        want("groundZ", abs(world[:, 2].min()) < 0.004, round(float(world[:, 2].min()), 4))
        want("noseToMinusY", world[:, 1].min() < -0.55 and world[np.argmax(world[:, 2]), 1] < 0, round(float(world[:, 1].min()), 4))
        want("sizeM_width_length_height", 0.15 < size[0] < 0.35 and 1.0 < size[1] < 1.4 and 0.65 < size[2] < 0.8,
             [round(float(x), 4) for x in size])
    out["ok"], out["failed"] = not fails, fails
    print(json.dumps(out))
    return out["ok"]


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    try:
        ok = verify() if "--verify" in args else shape_only(args[args.index("--shape") + 1]) if "--shape" in args else build()
    except Exception:
        import traceback
        traceback.print_exc()
        ok = False
    sys.stdout.flush()
    sys.exit(0 if ok else 1)
