"""
PLACEHOLDER LABRADOR - a scripted stand-in dog so the mixo-k9 pipeline can run end to end
before the owner has a real sculpt. IT IS NOT THE LABRADOR: no anatomy, weights or colours
here were approved by anyone. Everything it makes is tagged k9_placeholder = True and named
*_PLACEHOLDER_*; replace the whole of blender/placeholder/ when the real breed exists.

Build (writes dogs.blend, k9_out/labrador/detail.glb, labrador.placeholder.json, preview.png,
all next to this file):
  "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup \
      --python blender/placeholder/make_placeholder_labrador.py
Verify (fresh Blender, re-imports the GLB, prints one JSON line, exits non-zero on failure):
  ... --python blender/placeholder/make_placeholder_labrador.py -- --verify

The rig, Check and Export are the K9 panel's own code (blender/k9_panel.py), imported, never
copied: the placeholder goes through exactly the door a real dog will.
Same frame as the panel: metres, Z up, nose to -Y, left = +X, paws on Z = 0.
"""

import importlib.util
import json
import math
import os
import struct
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("k9_panel", os.path.join(HERE, "..", "k9_panel.py"))
sys.dont_write_bytecode = True   # no blender/__pycache__ left in the repo
k9 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(k9)   # __name__ is not "__main__", so nothing registers and no CLI runs

BREED = "Labrador"            # the collection name decides the export folder; the tag says placeholder
BODY = "Labrador_PLACEHOLDER_body"
TAG = "k9_placeholder"
BLEND = os.path.join(HERE, "dogs.blend")
GLB = os.path.join(HERE, "k9_out", "labrador", "detail.glb")
INFO = os.path.join(HERE, "labrador.placeholder.json")
PREVIEW = os.path.join(HERE, "preview.png")

WITHERS_M = 0.57              # what the panel's bone table is sized for
VOXEL_M = 0.0075              # remesh cell; ears and tail tip must stay over two cells thick
MAX_INFLUENCES = 4            # glTF's JOINTS_0 carries four

# Fit morph names: look-0.1.0.json is still a stub with no ids, so these are this file's
# proposal (kebab ids like the catalogue, "min"/"max" as spec 04B applyFit names the pair).
FIT = {
    "build":         ("fit.build.min", "fit.build.max"),
    "leg-length":    ("fit.leg-length.min", "fit.leg-length.max"),
    "muzzle-length": ("fit.muzzle-length.min", "fit.muzzle-length.max"),
}
# Region masks as vertex groups "region.<id>". The prefix keeps them apart from bone groups,
# which is what makes them safe to leave out of weight normalisation. Only `body` and `belly`
# are named by the spec so far (Gate B); the rest fall out of the bone weights for free.
REGION_BONES = {
    "head": ("head", "snout", "jaw", "tongue", "eye"),
    "ear.L": ("ear.01.L", "ear.02.L", "ear.03.L"), "ear.R": ("ear.01.R", "ear.02.R", "ear.03.R"),
    "tail": ("tail",),
    "legs": ("upper_arm", "forearm", "front_pa", "shin", "hind_pa"),
}
TRUNK_BONES = ("pelvis", "spine", "neck", "scapula", "thigh")

COAT, BELLY, DARK = "#c99a4e", "#ead2a0", "#15110e"   # placeholder colours, nobody's coat chart


# ----------------------------------------------------------------------------------------
# Shape: chains of overlapping ellipsoids, unioned by the voxel remesh. A station is
# (centre xyz, radii xyz); a single-number radius means a sphere.
# ----------------------------------------------------------------------------------------
def unit_sphere():
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=1.0)
    verts = np.array([v.co for v in bm.verts])
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return verts, faces


def ellipsoids(stations):
    """[(centre, radii)] closely spaced along the chain. Trap: do not grow one bmesh sphere
    by sphere - each create op rescans the whole mesh, which took minutes, not seconds."""
    stations = [(np.array(c, dtype=float), np.array(r if isinstance(r, tuple) else (r, r, r), dtype=float))
                for c, r in stations]
    out = []
    for (c0, r0), (c1, r1) in zip(stations, stations[1:] or stations):
        steps = max(1, math.ceil(np.linalg.norm(c1 - c0) / (0.35 * min(*r0, *r1))))
        out += [(c0 + (c1 - c0) * i / steps, r0 + (r1 - r0) * i / steps) for i in range(steps + 1)]
    return out


def side(stations, sign):
    return [((sign * c[0], c[1], c[2]), r) for c, r in stations]


EYE = (0.037, -0.452, 0.690)
NOSE = (0.0, -0.572, 0.642)

CENTRE = [   # trunk, neck, head, muzzle, tail
    [((0, -0.235, 0.440), (0.085, 0.07, 0.110)), ((0, -0.180, 0.435), (0.100, 0.07, 0.135)),
     ((0, -0.050, 0.440), (0.100, 0.07, 0.125)), ((0, 0.080, 0.455), (0.090, 0.07, 0.105)),
     ((0, 0.200, 0.460), (0.090, 0.07, 0.100)), ((0, 0.265, 0.455), (0.080, 0.05, 0.085))],
    [((0, -0.230, 0.480), (0.075, 0.07, 0.085)), ((0, -0.360, 0.650), (0.052, 0.05, 0.056))],
    [((0, -0.400, 0.680), (0.066, 0.075, 0.062))],
    [((0, -0.445, 0.640), (0.046, 0.04, 0.046)), ((0, -0.545, 0.623), (0.032, 0.03, 0.033))],
    [(NOSE, 0.017)],
    [((0, 0.285, 0.480), 0.036), ((0, 0.450, 0.445), 0.026), ((0, 0.635, 0.392), 0.014)],
]
LEFT = [     # mirrored to the right
    # front leg: shoulder, elbow, wrist, pastern, paw
    [((0.072, -0.245, 0.415), 0.046), ((0.085, -0.200, 0.300), 0.038),
     ((0.085, -0.200, 0.120), 0.028), ((0.085, -0.210, 0.045), 0.027)],
    [((0.085, -0.232, 0.023), (0.032, 0.046, 0.023))],
    # hind leg: hip, stifle, hock, pastern, paw
    [((0.078, 0.225, 0.430), (0.050, 0.075, 0.075)), ((0.085, 0.170, 0.300), (0.040, 0.050, 0.045)),
     ((0.085, 0.310, 0.160), 0.026), ((0.085, 0.300, 0.045), 0.025)],
    [((0.085, 0.272, 0.023), (0.030, 0.046, 0.023))],
    # drop ear along the ear chain, thin in X but over two voxels thick
    [((0.062, -0.372, 0.715), (0.012, 0.034, 0.022)), ((0.086, -0.378, 0.672), (0.011, 0.040, 0.030)),
     ((0.097, -0.392, 0.625), (0.010, 0.026, 0.020))],
    [(EYE, 0.012)],
]


def build_body(coll):
    chains = CENTRE + [side(stations, sign) for stations in LEFT for sign in (1, -1)]
    sphere, sphere_faces = unit_sphere()
    verts, faces = [], []
    for centre, radii in (e for stations in chains for e in ellipsoids(stations)):
        faces += [[i + len(verts) * len(sphere) for i in face] for face in sphere_faces]
        verts.append(sphere * radii + centre)
    blobs = bpy.data.meshes.new("blobs")
    blobs.from_pydata(np.concatenate(verts), [], faces)
    src = bpy.data.objects.new("blobs", blobs)
    coll.objects.link(src)
    remesh = src.modifiers.new("Remesh", "REMESH")
    remesh.mode, remesh.voxel_size, remesh.adaptivity = "VOXEL", VOXEL_M, 0.0
    smooth = src.modifiers.new("Smooth", "SMOOTH")   # takes the sphere-chain ripples off
    smooth.factor, smooth.iterations = 0.5, 8
    mesh = bpy.data.meshes.new_from_object(src.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(src)
    bpy.data.meshes.remove(blobs)
    mesh.name = BODY
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))   # flat shading would split verts in the GLB
    body = bpy.data.objects.new(BODY, mesh)
    coll.objects.link(body)
    return body


def coords(mesh, attr="co"):
    out = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get(attr, out)
    return out.reshape(-1, 3)


def withers_height(co):
    return float(co[np.abs(co[:, 1] + 0.16) < 0.03][:, 2].max())   # behind the neck, over the shoulder blades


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
LEG_TOP_Z, MUZZLE_BACK_Y = 0.30, -0.47


def fit_legs(p, k):      # stretch everything under the chest, lift everything above it
    out = p.copy()
    out[:, 2] = np.where(p[:, 2] < LEG_TOP_Z, p[:, 2] * (1 + k), p[:, 2] + k * LEG_TOP_Z)
    return out


def fit_muzzle(p, k):    # stretch what is in front of the eyes
    out = p.copy()
    front = p[:, 1] < MUZZLE_BACK_Y
    out[front, 1] = MUZZLE_BACK_Y + (p[front, 1] - MUZZLE_BACK_Y) * (1 + k)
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
    }
    heads = np.array([rig.data.bones[n].head_local for n in bones], dtype=np.float32)
    body.shape_key_add(name="Basis")
    offsets = {}
    for name, fn in morphs.items():
        body.shape_key_add(name=name).data.foreach_set("co", fn(co).astype(np.float32).ravel())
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
    for region, mask in masks.items():
        group = body.vertex_groups.new(name="region." + region)
        for v in np.nonzero(mask > 1e-3)[0]:
            group.add([int(v)], float(mask[v]), "REPLACE")

    # One material; the colours ride on a per-vertex attribute so the GLB stays one
    # primitive (a second material would cut the watertight surface in two).
    linear = lambda h: np.array([((int(h[i:i + 2], 16) / 255 + 0.055) / 1.055) ** 2.4 for i in (1, 3, 5)])
    rgb = linear(COAT) + (linear(BELLY) - linear(COAT)) * masks["belly"][:, None]
    spots = [(NOSE, 0.021)] + [((s * EYE[0], EYE[1], EYE[2]), 0.0125) for s in (1, -1)]
    for centre, radius in spots:
        rgb[np.linalg.norm(co - np.array(centre), axis=1) < radius] = linear(DARK)
    attr = mesh.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    attr.data.foreach_set("color", np.hstack([rgb, np.ones((len(co), 1))]).astype(np.float32).ravel())
    mat = bpy.data.materials.new("K9_PLACEHOLDER_coat")
    mat[TAG] = True
    nodes = mat.node_tree.nodes
    shader = nodes["Principled BSDF"]
    shader.inputs["Roughness"].default_value = 0.8
    colour = nodes.new("ShaderNodeVertexColor")
    colour.layer_name = "Col"
    mat.node_tree.links.new(colour.outputs["Color"], shader.inputs["Base Color"])
    mesh.materials.append(mat)
    return sorted(masks)


def render_preview(body):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "VERTEX"
    scene.display.shading.show_cavity = True
    scene.display.shading.show_shadows = True
    scene.render.resolution_x, scene.render.resolution_y = 1200, 900
    scene.render.filepath = PREVIEW
    cam = bpy.data.objects.new("preview_cam", bpy.data.cameras.new("preview_cam"))
    scene.collection.objects.link(cam)
    cam.location = (1.25, -1.55, 0.80)                       # 3/4 view from the dog's front left
    cam.rotation_euler = (Vector((0, 0.04, 0.36)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 55
    scene.camera = cam
    bpy.ops.render.render(write_still=True)


def tri_count(mesh):
    return sum(len(p.vertices) - 2 for p in mesh.polygons)


def build():
    units = bpy.context.scene.unit_settings
    units.system, units.scale_length, units.length_unit = "METRIC", 1.0, "MILLIMETERS"   # D-UNIT-1
    for obj in list(bpy.data.objects):          # factory cube, light, camera
        bpy.data.objects.remove(obj)
    k9.create_master()
    coll = k9.new_dog(BREED)
    rig = k9.dog_rig(coll)
    body = build_body(coll)
    co = coords(body.data)
    height = withers_height(co)
    assert abs(height - WITHERS_M) < 0.01, f"withers at {height:.3f} m, want {WITHERS_M}"
    assert abs(co[:, 2].min()) < 0.004, f"paws at z = {co[:, 2].min():.4f}, want 0"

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
        "note": "Scripted stand-in made by make_placeholder_labrador.py. Not the Labrador; nothing here is approved.",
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
    render_preview(body)   # after the save: the camera is not part of dogs.blend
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
        want("triangles", 20000 <= tri_count(mesh) <= 60000, tri_count(mesh))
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
        ok = verify() if "--verify" in args else build()
    except Exception:
        import traceback
        traceback.print_exc()
        ok = False
    sys.stdout.flush()
    sys.exit(0 if ok else 1)
