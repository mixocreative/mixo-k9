"""
DRAFT LABRADOR - SHARED HELPERS. This file no longer builds a dog: the dense voxel sculpt it made was
rejected (owner, 2026-12-14) and make_labrador_cage.py now seeds a low-poly cage instead. What is
left is what that builder and blender/parts/make_parts.py both use:
  fit_rig, skin, add_fit_morphs, add_regions_and_colour   the dog's rig, weights, morphs, regions
  studio, render_views, VIEWS                             the render studio
  remeshed, drop_inner_shells                             voxel union (parts' composite renders)
  verify                                                  re-import the exported GLB and check it
Debt: the name is wrong now (blender/parts imports it by this name; rename both together), and the
studio wants its own file once a third script needs it.

The rig, Check and Export are the K9 panel's own code (blender/k9_panel.py), imported, never copied.
Same frame as the panel: metres, Z up, nose to -Y, left = +X, paws on Z = 0.
"""

import importlib.util
import json
import os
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
VOXEL_M = 0.003               # remesh cell of remeshed(): fine enough for lips and nostrils
MAX_INFLUENCES = 4            # glTF's JOINTS_0 carries four
TRIANGLES = (30000, 120000)   # of the exported surface: the cage's quads x 16 x 2 at subdivision 2

# Fit morph names: look-0.1.0.json is still a stub with no ids, so these are this file's
# proposal (kebab ids like the catalogue, "min"/"max" as spec 04B applyFit names the pair).
# The fit sliders, in the order the app shows them. Each id gets the shape keys <id>.min and <id>.max;
# FIT_MORPHS below says what each one does.
FIT_IDS = ("build", "body-length", "leg-length", "muzzle-length",     # the first four: spec 04B and D-PARTS-1
           "head-size", "skull-width", "muzzle-depth", "ear-set", "neck-length", "neck-thickness",
           "chest-depth", "chest-width", "belly-tuck", "topline", "tail-set")   # owner, 2026-12-14: "recreate their own dog"
FIT = {control: (f"fit.{control}.min", f"fit.{control}.max") for control in FIT_IDS}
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
# Voxel union of closed meshes (used by blender/parts for its composite renders).
# ----------------------------------------------------------------------------------------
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
        # the nearest vertices: 40 of a dense skin, a handful of a low-poly cage
        reach = max(np.sort(dist)[min(40, max(5, len(co) // 300))], 1e-6)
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


def ramp(v, a, b):
    """0 at a, 1 at b, smooth between; a may be the larger."""
    t = np.clip((np.asarray(v, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# Landmarks of the draft Labrador the newer fits are written against. A breed fitted from another
# reference passes its own (see FitFrame in make_breed.py when there is one); until then, these.
HEAD_PIVOT = np.array((0, -0.345, 0.640))      # where the head meets the neck
NECK_BASE = np.array((0, -0.215, 0.520))       # neck.01's head
NECK_AXIS = np.array((0, -0.110, 0.112))       # from there to the head joint
MUZZLE_MID_Z = 0.637


def neck_station(p):
    """How far along the neck a point is: 0 at its base, 1 at the head joint (less or more beyond)."""
    return (p - NECK_BASE) @ NECK_AXIS / (NECK_AXIS @ NECK_AXIS)


def fit_head_size(p, k):         # the whole head about the top of the neck
    return p + (p - HEAD_PIVOT) * (k * ramp(p[:, 1], -0.30, -0.36))[:, None]


def fit_skull_width(p, k):       # the skull and cheeks, not the muzzle; the ears ride out with it
    out = p.copy()
    out[:, 0] *= 1 + k * ramp(p[:, 1], -0.30, -0.345) * ramp(p[:, 1], -0.50, -0.455)
    return out


def fit_muzzle_depth(p, k):      # ahead of the stop, taller or shallower about its middle line
    out = p.copy()
    out[:, 2] = MUZZLE_MID_Z + (p[:, 2] - MUZZLE_MID_Z) * (1 + k * ramp(p[:, 1], -0.455, -0.48))
    return out


def fit_neck_length(p, k):       # slide the head along the neck; the neck stretches between
    return p + NECK_AXIS / np.linalg.norm(NECK_AXIS) * (k * ramp(neck_station(p), 0, 1))[:, None]


def fit_neck_thickness(p, k):    # out from the neck's axis, fading into the shoulders and the head
    t = neck_station(p)
    on_axis = NECK_BASE + np.outer(t, NECK_AXIS)
    return p + (p - on_axis) * (k * ramp(t, -0.15, 0.25) * ramp(t, 1.15, 0.75))[:, None]


def fit_chest_depth(p, k):       # the brisket drops between and behind the forelegs; the legs stay
    leg = ramp(np.abs(p[:, 0]), 0.035, 0.060) * ramp(p[:, 2], 0.36, 0.29)
    out = p.copy()
    out[:, 2] -= k * ramp(p[:, 1], -0.31, -0.25) * ramp(p[:, 1], 0.08, 0.0) * ramp(p[:, 2], 0.42, 0.30) * (1 - leg)
    return out


def fit_chest_width(p, k):       # the ribs and the forelegs with them: a wide dog stands wide
    out = p.copy()
    out[:, 0] *= 1 + k * ramp(p[:, 1], -0.34, -0.30) * ramp(p[:, 1], 0.10, 0.02) * ramp(p[:, 2], 0.62, 0.54)
    return out


def fit_belly_tuck(p, k):        # the underline behind the ribs rises; the hind legs stay
    leg = ramp(np.abs(p[:, 0]), 0.020, 0.045) * ramp(p[:, 2], 0.37, 0.31) * ramp(p[:, 1], 0.04, 0.08)
    out = p.copy()
    out[:, 2] += k * ramp(p[:, 1], -0.10, 0.0) * ramp(p[:, 1], 0.22, 0.14) * ramp(p[:, 2], 0.42, 0.30) * (1 - leg)
    return out


def fit_topline(p, k):           # the back falls away from the withers to the croup (k < 0: rises)
    out = p.copy()
    out[:, 2] -= k * ramp(p[:, 1], -0.15, 0.27) * ramp(p[:, 2], 0.38, 0.50)
    return out


def fit_tail_set(p, k):          # the tail's root, and the tail with it, higher or lower on the croup
    out = p.copy()
    out[:, 2] += k * ramp(p[:, 1], 0.27, 0.32) * ramp(p[:, 2], 0.40, 0.44)
    return out


# control: (what a slider value k does to points, k at .min, k at .max). All are continuous functions
# of position, so the skin stays closed and the same function moves the joints.
FIT_MORPHS = {
    "body-length": (fit_back, -0.10, 0.25), "leg-length": (fit_legs, -0.15, 0.15), "muzzle-length": (fit_muzzle, -0.25, 0.25),
    "head-size": (fit_head_size, -0.12, 0.12), "skull-width": (fit_skull_width, -0.14, 0.14),
    "muzzle-depth": (fit_muzzle_depth, -0.16, 0.16), "neck-length": (fit_neck_length, -0.030, 0.035),
    "neck-thickness": (fit_neck_thickness, -0.14, 0.16), "chest-depth": (fit_chest_depth, -0.018, 0.022),
    "chest-width": (fit_chest_width, -0.12, 0.12), "belly-tuck": (fit_belly_tuck, -0.018, 0.022),
    "topline": (fit_topline, -0.012, 0.035), "tail-set": (fit_tail_set, -0.020, 0.020),
}
EAR_SET_M = 0.010   # ear-set: how far the dog's own ears (region ear-own) move up or down


def add_fit_morphs(body, rig, bones, w, own=None):
    """Every FIT shape key on `body` (value 0), and {key: {bone: joint offset}}. `own` is the
    {region: mask} of the dog's own ears and tail; without it ear-set has nothing to move."""
    mesh = body.data
    co, normal = coords(mesh), coords(mesh, "normal")
    trunk = w[:, [i for i, n in enumerate(bones) if n.startswith(TRUNK_BONES)]].sum(axis=1)
    # Trap: skin moved along its normal crosses itself wherever two skins lie close (ear leather,
    # toes, lids, nostrils). No vertex goes further than a fifth of its shortest edge.
    edges = np.array([e.vertices[:] for e in mesh.edges])
    length = np.linalg.norm(co[edges[:, 0]] - co[edges[:, 1]], axis=1)
    room = np.full(len(co), np.inf)
    for end in (0, 1):
        np.minimum.at(room, edges[:, end], length)
    # The head keeps its size whatever the build (a fat dog has the same skull, and the cheek must not meet the ear).
    head = w[:, [i for i, n in enumerate(bones) if n.startswith(REGION_BONES["head"] + ("ear",))]].sum(axis=1)
    share = 0.35 * (1 - head) + 0.65 * trunk
    thicken = lambda p, metres: p + normal * (np.sign(metres) * np.minimum(abs(metres) * share, 0.2 * room))[:, None]
    # The ear's own skin, eased in over the first centimetres below its root so the root does not fold.
    root = np.array(anatomy.EAR[0][0])
    from_root = np.linalg.norm(np.column_stack([np.abs(co[:, 0]), co[:, 1], co[:, 2]]) - root, axis=1)
    ears = np.zeros(len(co)) if own is None else (own["ear-own.L"] + own["ear-own.R"]) * ramp(from_root, 0.01, 0.05)
    heads = np.array([rig.data.bones[n].head_local for n in bones], dtype=np.float32)
    ear_bones = np.array([n.startswith("ear.") for n in bones], dtype=float)
    # Build moves skin along its normal, which a joint does not have, and ear-set moves the ears'
    # own skin, which a position cannot say: each brings its own rule for the joints.
    special = {"build": (lambda k: thicken(co, k), lambda k: heads, -0.008, 0.014),
               "ear-set": (lambda k: co + np.outer(ears, (0, 0, k)), lambda k: heads + np.outer(ear_bones, (0, 0, k)), -EAR_SET_M, EAR_SET_M)}
    body.shape_key_add(name="Basis")
    offsets = {}
    for control, names in FIT.items():
        if control in special:
            skin_at, joints_at, lo, hi = special[control]
        else:
            fn, lo, hi = FIT_MORPHS[control]
            skin_at, joints_at = (lambda k, fn=fn: fn(co, k)), (lambda k, fn=fn: fn(heads, k))
        for name, k in zip(names, (lo, hi)):
            key = body.shape_key_add(name=name)
            key.data.foreach_set("co", skin_at(k).astype(np.float32).ravel())
            # Trap: Blender 5 gives a new shape key value 1.0, and the glTF exporter writes the values
            # as the mesh's default morph weights - the dog would load with every fit at full.
            key.value = 0.0
            moved = joints_at(k) - heads
            offsets[name] = {n: [round(float(x), 6) for x in d] for n, d in zip(bones, moved) if np.abs(d).max() > 1e-9}
    return offsets


def add_regions_and_colour(body, bones, w, own=None, dark=None):
    """`own` ({region id: mask}) and `dark` (0..1 per vertex) replace the guesses from distance when
    the caller knows them exactly (the cage builder does: it made those vertices)."""
    mesh = body.data
    co, normal = coords(mesh), coords(mesh, "normal")
    of = lambda prefixes: w[:, [i for i, n in enumerate(bones) if n.startswith(prefixes)]].sum(axis=1)
    masks = {"body": np.ones(len(co)),
             # soft: how much the skin faces the ground, on the trunk only
             "belly": np.clip(-normal[:, 2] / 0.7, 0, 1) * np.clip(of(TRUNK_BONES) * 1.5, 0, 1)}
    masks.update({region: of(prefixes) for region, prefixes in REGION_BONES.items()})
    masks.update(anatomy.own_masks(co) if own is None else own)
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
    for centre, radii, strength in spots if dark is None else ():   # nose leather, eye rims, eyes; a soft edge, a hard one shows every triangle
        spot = np.clip((1.1 - np.linalg.norm((co - np.array(centre)) / radii, axis=1)) / 0.12, 0, 1)[:, None] * strength
        rgb = rgb + (linear(DARK) - rgb) * spot
    if dark is not None:
        rgb = rgb + (linear(DARK) - rgb) * np.asarray(dark)[:, None]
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


def self_hits(mesh, where=False):
    """How many pairs of triangles that share no corner cross each other: 0 for a surface that does
    not pass through itself (D-LABEL-1); `where` gives their places (to 1 cm) instead. The app
    rebuilds a dog that does, which costs seconds.
    Trap: a quad is tested split along BOTH its diagonals. Which one the exporter picks is not this
    script's to say, and two bent quads a hair apart cross on one split and not on the other: dogs
    that counted 0 here on Blender's split counted 2 to 9 in the app."""
    from mathutils.bvhtree import BVHTree
    points = [v.co.copy() for v in mesh.vertices]
    tris = []
    for poly in mesh.polygons:
        v = poly.vertices[:]
        tris += [(v[0], v[1], v[2])] if len(v) == 3 else [(v[0], v[1], v[2]), (v[0], v[2], v[3]), (v[0], v[1], v[3]), (v[1], v[2], v[3])]
    tree = BVHTree.FromPolygons(points, tris)
    hits = [a for a, b in tree.overlap(tree) if a < b and not set(tris[a]) & set(tris[b])]
    places = sorted({tuple(round(x, 2) for x in sum((points[i] for i in tris[a]), Vector()) / 3) for a in hits})
    return places if where else len(hits)


def tri_count(mesh):
    return sum(len(p.vertices) - 2 for p in mesh.polygons)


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
        want("selfIntersections", self_hits(mesh) == 0, self_hits(mesh))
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
