"""
MAKE PARTS - the swappable ear and tail parts (D-PARTS-1) as catalogue items. Blender 5.2, headless.

parts.blend IS THE SOURCE: one collection per part, each a low-poly all-quad CAGE with two live
modifiers, Armature then Subdivision Surface (level 2). A person edits a part by opening
parts.blend, moving the cage's vertices (or adding a loop), saving, and running the export.

Export (the default): reads the cages AS THEY ARE in parts.blend, subdivides and skins them, runs
the checks, and writes catalogue/ears|tails/<id>/1.glb + 1.json + 1.png, renders/ and
parts.report.json. It never writes parts.blend.
  "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup \
      --python blender/parts/make_parts.py [-- --only ear-rose,tail-plume]
Look only (renders and the report into a folder; nothing in the repo is written):
  ... --python blender/parts/make_parts.py -- --look C:/some/folder [--only ...]
Exits non-zero if a cage is missing, is not all quads, has an unskinned vertex, is under print
thickness, or if the part or its Labrador + part voxel union is not one closed solid. A part that
fails is still rendered (to look at) but its catalogue files are left as they were.

Seed: makes a cage from part_shapes.py ONLY for a part parts.blend does not have yet.
  ... --python blender/parts/make_parts.py -- --seed [--force ear-rose,tail-plume]
Trap: --force rebuilds the named cages from part_shapes.py and THROWS AWAY any hand edit of them
(it prints which). Without --force, seeding never touches a cage that exists.
Trap: a cage's vertex groups are its skin. A vertex added by hand needs weights on the chain's
bones (Blender's loop cut and subdivide interpolate them; a vertex made from nothing has none).

What a part file is (the contract the app will read):
  - 1.glb: the SUBDIVIDED cage, one mesh in the MASTER rig's space (metres; glTF +Y up, facing +Z),
    its root at the head of the chain's first bone, skinned to joints named as the chain's bones at
    the master's rest positions. An ear is the LEFT ear; the right one is its mirror in X.
  - 1.json: the chain, the attach bone, the master chain length the solid was sized for
    (scale = the breed's fitted chain length / lengthReferenceM), and the mask regions it hides.

The composite renders put each part on the draft Labrador (blender/placeholder/dogs.blend): the
dog's own ear or tail skin (region.*-own) is deleted, the hole filled, the part moved to the
dog's chain (root to root, uniform scale by chain length, no turn) and unioned: by Blender's
exact boolean (reported) and by the voxel remesh that made that draft dog (required, and rendered).
Trap: that rigid fit and that voxel union are this script's, for looking at a join; they author
nothing. How the app fits and unions a part (D-PARTS-1, spec 04B) is the app's step.

Debt: the studio and render_views are borrowed from the placeholder script, which is to be
deleted when the real Labrador lands. Cut them into their own file then (its header says so).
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
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.dont_write_bytecode = True   # no __pycache__ left in the repo


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


k9 = load("k9_panel", os.path.join(HERE, "..", "k9_panel.py"))
shapes = load("part_shapes", os.path.join(HERE, "part_shapes.py"))
ph = load("make_placeholder_labrador", os.path.join(HERE, "..", "placeholder", "make_placeholder_labrador.py"))

RENDERS = os.path.join(HERE, "renders")
REPORT = os.path.join(HERE, "parts.report.json")
BLEND = os.path.join(HERE, "parts.blend")
SUBDIVISION = 2
DOG_RIG = "Labrador_rig"
PRINT_TALL_MM, PRINT_WALL_MM = 100, 1.2      # the print a part's thickness is judged at

KINDS = {   # kind: catalogue folder, the chain's bones root to tip, the dog's own skin a part replaces
    "ear": dict(folder="ears", chain=["ear.01.L", "ear.02.L", "ear.03.L"], sides=["L", "R"],
                hides=["ear-own.L", "ear-own.R"], needs="ear-chain", views=("lab_ear", "lab_ear_side")),
    "tail": dict(folder="tails", chain=["tail.01", "tail.02", "tail.03", "tail.04", "tail.05"], sides=["centre"],
                 hides=["tail-own"], needs="tail-chain", views=("lab_tail", "lab_tail_side")),
}
ph.VIEWS.update({   # name: (camera position, look-at point, lens mm); added to the placeholder's own
    "lab_ear": ((0.80, -1.50, 0.80), (0, -0.40, 0.655), 150),
    "lab_ear_side": ((1.7, -0.40, 0.66), (0, -0.40, 0.645), 150),
    "lab_tail": ((1.9, 2.3, 0.85), (0, 0.42, 0.42), 100),
    "lab_tail_side": ((3.0, 0.42, 0.45), (0, 0.42, 0.40), 100),
})
side_of = lambda name, side: name[:-2] + "." + side if name.endswith(".L") else name


def chain_length(joints):
    return float(np.linalg.norm(np.diff(np.array(joints), axis=0), axis=1).sum())


def master_chain(kind, side="L"):
    """The chain's joints in the master rig, root to tip: each bone's head, then the last tail."""
    table = {name: (head, tail) for name, _, head, tail in k9.expand_bone_table()}
    bones = [side_of(b, side) for b in KINDS[kind]["chain"]]
    return [table[b][0] for b in bones] + [table[bones[-1]][1]]


# ----------------------------------------------------------------------------------------
# One part: mesh, skin, checks.
# ----------------------------------------------------------------------------------------
def solid_report(mesh, hits=True):
    """What makes a mesh one printable solid: no edge with other than two faces, and one shell.
    shells counts the skins that enclose volume, pockets the ones that enclose air inside it (a
    voxel union seals one wherever a flap closes on the body). selfHits counts triangle pairs that
    cross without sharing a corner; it is slow on a whole dog, so `hits` can skip it."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    shell_of, volumes = {}, []
    for start in bm.verts:
        if start.index in shell_of:
            continue
        shell_of[start.index] = len(volumes)
        volumes.append(0.0)
        stack = [start]
        while stack:
            for e in stack.pop().link_edges:
                for other in e.verts:
                    if other.index not in shell_of:
                        shell_of[other.index] = shell_of[start.index]
                        stack.append(other)
    for f in bm.faces:
        a, b, c = (v.co for v in f.verts)
        volumes[shell_of[f.verts[0].index]] += a.dot(b.cross(c)) / 6
    out = {"triangles": len(bm.faces), "openEdges": sum(1 for e in bm.edges if len(e.link_faces) != 2),
           "shells": sum(v > 0 for v in volumes), "pockets": sum(v <= 0 for v in volumes),
           "volumeCm3": round(sum(volumes) * 1e6, 1)}
    if hits:
        corners = [frozenset(v.index for v in f.verts) for f in bm.faces]
        tree = BVHTree.FromBMesh(bm)
        out["selfHits"] = sum(1 for a, b in tree.overlap(tree) if a < b and not (corners[a] & corners[b]))
    bm.free()
    out["watertight"] = out["openEdges"] == 0 and out["shells"] == 1
    return out


def mesh_from(name, verts, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    return mesh


def thinnest_wall(solid):
    """The thinnest wall of the subdivided solid, metres: from every vertex, straight in, to the
    other side. No knowledge of how the cage was made, so it holds for a hand-edited one."""
    tree = BVHTree.FromPolygons([v.co for v in solid.vertices], [p.vertices for p in solid.polygons])
    return min(tree.ray_cast(v.co - v.normal * 1e-4, -v.normal)[3] or 0 for v in solid.vertices)


def seed_cage(part_id):
    """A new cage from part_shapes.py, in its own collection, in the master rig's space: the mesh,
    its armature of chain bones, its skin, then Armature and Subdivision Surface, both live."""
    kind = shapes.PARTS[part_id]["kind"]
    bones = KINDS[kind]["chain"]
    joints = master_chain(kind)
    local, quads, t = shapes.build(part_id, chain_length(joints))
    home = bpy.data.collections.new(part_id)
    bpy.context.scene.collection.children.link(home)
    obj = bpy.data.objects.new(part_id, mesh_from(part_id, local + np.array(joints[0]), quads))
    home.objects.link(obj)
    obj.data.materials.append(coat_material())

    rig = bpy.data.objects.new(part_id + "_rig", bpy.data.armatures.new(part_id + "_rig"))
    home.objects.link(rig)
    with k9.edit_bones(rig) as edit:
        parent = None
        for name, head, tail in zip(bones, joints, joints[1:]):
            bone = edit.new(name)
            bone.head, bone.tail, bone.parent = head, tail, parent
            bone.align_roll(Vector((0, -1, 0)) if abs(bone.y_axis.z) > 0.9 else Vector((0, 0, 1)))   # the panel's roll rule
            parent = bone
    weights = shapes.chain_weights(t, len(bones))
    for b, name in enumerate(bones):
        group = obj.vertex_groups.new(name=name)
        for v in np.nonzero(weights[:, b] > 1e-4)[0]:
            group.add([int(v)], float(weights[v, b]), "REPLACE")
    obj.parent = rig
    obj.modifiers.new("Armature", "ARMATURE").object = rig
    smooth = obj.modifiers.new("Subdivision", "SUBSURF")    # after the armature, so a posed cage is still smoothed
    smooth.levels = smooth.render_levels = SUBDIVISION


def seed(force):
    """parts.blend gains a cage for every part it lacks; only the parts named in `force` are rebuilt."""
    if os.path.exists(BLEND):
        bpy.ops.wm.open_mainfile(filepath=BLEND)
    else:
        for obj in list(bpy.data.objects):          # factory cube, light, camera
            bpy.data.objects.remove(obj)
        units = bpy.context.scene.unit_settings
        units.system, units.scale_length, units.length_unit = "METRIC", 1.0, "MILLIMETERS"   # D-UNIT-1
    made, rebuilt = [], []
    for part_id in shapes.PARTS:
        home = bpy.data.collections.get(part_id)
        if home and part_id not in force:
            continue
        if home:
            for obj in list(home.objects):
                data = obj.data
                bpy.data.objects.remove(obj)
                (bpy.data.meshes if isinstance(data, bpy.types.Mesh) else bpy.data.armatures).remove(data)
            bpy.data.collections.remove(home)
        seed_cage(part_id)
        (rebuilt if home else made).append(part_id)
    if made or rebuilt:                                      # nothing to add: the file is not rewritten
        bpy.context.preferences.filepaths.save_version = 0      # no parts.blend1 beside it
        bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
    print(json.dumps({"k9": "parts-seed", "made": made, "rebuiltDiscardingEdits": rebuilt,
                      "kept": [p for p in shapes.PARTS if p not in made + rebuilt]}))
    return True


def read_part(part_id):
    """A part as it is in parts.blend: the cage, its rig, the subdivided `solid`, and what is wrong
    with the cage in plain words (nothing, for a cage that can ship)."""
    kind = shapes.PARTS[part_id]["kind"]
    obj, rig = bpy.data.objects.get(part_id), bpy.data.objects.get(part_id + "_rig")
    if not obj or not rig:
        raise k9.K9Error(f"parts.blend has no cage '{part_id}' with its '{part_id}_rig': run --seed")
    joints = master_chain(kind)
    groups = {obj.vertex_groups[b].index for b in KINDS[kind]["chain"] if b in obj.vertex_groups}
    loose = sum(1 for v in obj.data.vertices if abs(sum(g.weight for g in v.groups if g.group in groups) - 1) > 0.01)
    faults = []
    if any(len(p.vertices) != 4 for p in obj.data.polygons):
        faults.append("the cage is not all quads")
    if loose:
        faults.append(f"{loose} cage vertices are not fully weighted to the chain's bones")
    if [(m.type, getattr(m, "levels", None)) for m in obj.modifiers] != [("ARMATURE", None), ("SUBSURF", SUBDIVISION)]:
        faults.append(f"modifiers must be Armature then Subdivision Surface level {SUBDIVISION}")
    obj.hide_render = rig.hide_render = True
    solid = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    return dict(id=part_id, kind=kind, obj=obj, rig=rig, solid=solid, verts=np.array([v.co for v in solid.vertices]),
                faces=[list(p.vertices) for p in solid.polygons], joints=joints, cageFaults=faults,
                cageQuads=len(obj.data.polygons), lengthReferenceM=round(chain_length(joints), 4),
                minThicknessM=round(thinnest_wall(solid), 4))


def coat_material():
    mat = bpy.data.materials.get("part_coat")
    if not mat:
        mat = bpy.data.materials.new("part_coat")
        mat.use_nodes = True
        shader = mat.node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = (*coat_linear(), 1)
        shader.inputs["Roughness"].default_value = 0.72
    return mat


def coat_linear():
    return [((int(ph.COAT[i:i + 2], 16) / 255 + 0.055) / 1.055) ** 2.4 for i in (1, 3, 5)]


# ----------------------------------------------------------------------------------------
# The catalogue item: GLB + JSON.
# ----------------------------------------------------------------------------------------
def glb_facts(path):
    """Joint names and triangle count read back from the GLB's JSON chunk: the file, not the scene."""
    with open(path, "rb") as file:
        magic, _, _, size, _ = struct.unpack("<4sIII4s", file.read(20))
        assert magic == b"glTF", path
        gltf = json.loads(file.read(size))
    prim = gltf["meshes"][0]["primitives"]
    assert len(gltf["meshes"]) == 1 and len(prim) == 1, "a part is one mesh, one primitive"
    assert {"POSITION", "NORMAL", "JOINTS_0", "WEIGHTS_0"} <= set(prim[0]["attributes"]), prim[0]["attributes"]
    return [gltf["nodes"][j]["name"] for j in gltf["skins"][0]["joints"]], gltf["accessors"][prim[0]["indices"]]["count"] // 3


def export_item(part, wall_mm):
    spec, kind = shapes.PARTS[part["id"]], KINDS[part["kind"]]
    folder = os.path.join(REPO, "catalogue", kind["folder"], part["id"])
    os.makedirs(folder, exist_ok=True)
    for obj in bpy.context.scene.objects:
        obj.select_set(obj in (part["obj"], part["rig"]))
    # export_apply bakes the Subdivision Surface into the file and leaves the armature as the skin.
    bpy.ops.export_scene.gltf(filepath=os.path.join(folder, "1.glb"), export_format="GLB", use_selection=True,
                              export_yup=True, export_apply=True, export_skins=True, export_morph=False,
                              export_animations=False, export_materials="NONE")
    joints, triangles = glb_facts(os.path.join(folder, "1.glb"))
    assert joints == kind["chain"], joints
    assert triangles == part["cageQuads"] * 2 * 4 ** SUBDIVISION, (triangles, "the GLB is not the subdivided cage")
    item = {
        "schemaVersion": "0.1.0", "kind": part["kind"], "id": part["id"], "version": 1,
        "name": {"en": spec["title"], **spec["names"]},  # all three live in part_shapes.py, or the next export drops two
        "needs": {"chains": [kind["needs"]],
                  "bones": [side_of(b, s) for s in (["L", "R"] if part["kind"] == "ear" else [""]) for b in kind["chain"]]},
        "solid": "1.glb", "thumbnail": "1.png",
        "like": spec["like"],
        "chain": kind["chain"], "attachBone": kind["chain"][0], "sides": kind["sides"],
        "hides": kind["hides"],
        "lengthReferenceM": part["lengthReferenceM"],
        "cageQuads": part["cageQuads"], "triangles": triangles, "minThicknessM": part["minThicknessM"],
        "printNote": (f"Thinnest wall {part['minThicknessM'] * 1000:.1f} mm at master scale: {wall_mm:.2f} mm on a "
                      f"{PRINT_TALL_MM} mm-tall draft Labrador (a printer needs about {PRINT_WALL_MM} mm). "
                      "It scales with the breed's chain length."),
    }
    with open(os.path.join(folder, "1.json"), "w", encoding="utf-8", newline="\n") as file:
        file.write(json.dumps(item, indent=2) + "\n")
    return folder


# ----------------------------------------------------------------------------------------
# Renders.
# ----------------------------------------------------------------------------------------
def show_only(objects):
    for obj in bpy.data.objects:
        if obj.type == "MESH" and obj.name != "studio_floor":
            obj.hide_render = obj not in objects


def render(view, folder, suffix, studio, size=(800, 600)):
    bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = size
    ph.render_views(folder, names=[view], suffix=suffix, rig=studio)
    return os.path.join(folder, view + suffix + ".png")


def render_part(part, folder, studio, thumbnail=None):
    """The turntable: the part four times, a quarter turn apart, in one picture. Then the thumbnail."""
    verts = part["verts"]
    lo, hi = verts.min(axis=0), verts.max(axis=0)
    centre, radius = (lo + hi) / 2, float(np.linalg.norm(hi - lo)) / 2
    gap, lift = radius * 1.7, float(centre[2] - lo[2]) + 0.01
    turns = []
    for i in range(4):
        turn = bpy.data.objects.new(f"turn{i}", part["solid"])
        turn.matrix_world = (Matrix.Translation((i * gap, 0, lift)) @ Matrix.Rotation(math.radians(-90 * i), 4, "Z")
                             @ Matrix.Translation(-Vector(centre)))
        bpy.context.scene.collection.objects.link(turn)
        turns.append(turn)
    show_only(turns)
    middle = (1.5 * gap, 0, lift)
    ph.VIEWS["turntable"] = ((1.5 * gap + radius * 3, -radius * 17, lift + radius * 3), middle, 85)
    render("turntable", folder, "_" + part["id"], studio, (1000, 320))
    if thumbnail:
        show_only(turns[:1])
        ph.VIEWS["thumb"] = ((radius * 9, -radius * 12, lift + radius * 6), (0, 0, lift), 85)
        os.replace(render("thumb", folder, "_" + part["id"], studio, (256, 256)), thumbnail)
    for turn in turns:
        bpy.data.objects.remove(turn)


# ----------------------------------------------------------------------------------------
# The composite: the part on the draft Labrador.
# ----------------------------------------------------------------------------------------
def load_labrador():
    with bpy.data.libraries.load(ph.BLEND) as (_, dst):
        dst.objects = [ph.BODY, DOG_RIG]
    return dst.objects


def dog_chain(rig, kind, side):
    bones = [rig.data.bones[side_of(b, side)] for b in KINDS[kind]["chain"]]
    return [rig.matrix_world @ b.head_local for b in bones] + [rig.matrix_world @ bones[-1].tail_local]


def fit_matrix(master, dog):
    """Master chain to a dog's chain: root to root, scaled by chain length, never turned. A dog's
    chain points the way ITS OWN ear hangs or tail is carried; a swapped part brings its own."""
    return Matrix.Translation(Vector(dog[0])) @ Matrix.Scale(chain_length(dog) / chain_length(master), 4) @ Matrix.Translation(-Vector(master[0]))


def without_own(body, regions):
    """A copy of the dog's skin with its own ear or tail gone and the hole closed and rounded.
    Trap: the default ear is fused to the skull, so hiding it OPENS the head; a part can only be
    unioned once that hole is a surface again."""
    bm = bmesh.new()
    bm.from_mesh(body.data)
    layer = bm.verts.layers.deform.verify()
    # Trap: a new layer, and the fill, drop Python's hold on verts fetched before them. So the layer
    # is made first, and the verts near the hole are found again by it, not kept in a list.
    mark = bm.verts.layers.int.new("near_the_hole")
    groups = [body.vertex_groups["region." + r].index for r in regions]
    own = lambda v: any(v[layer].get(g, 0) > 0.5 for g in groups)
    doomed = [f for f in bm.faces if all(own(v) for v in f.verts)]
    while doomed:   # then peel any corner where two openings touch: a fill cannot close a figure of eight
        bmesh.ops.delete(bm, geom=doomed, context="FACES")
        doomed = list({f for v in bm.verts if sum(e.is_boundary for e in v.link_edges) > 2 for f in v.link_faces})
    rim = [e for e in bm.edges if e.is_boundary]
    near = {v for e in rim for v in e.verts}
    for _ in range(7):                                   # the skin round the opening, a few edges deep
        near |= {e.other_vert(v) for v in near for e in v.link_edges}
    for v in near:
        v[mark] = 1
    patch = set(bmesh.ops.triangulate(bm, faces=bmesh.ops.holes_fill(bm, edges=rim, sides=0)["faces"])["faces"])
    across = {e for f in patch for e in f.edges if all(g in patch for g in e.link_faces)}
    for g in bmesh.ops.subdivide_edges(bm, edges=list(across), cuts=8, use_grid_fill=False)["geom_inner"]:
        if isinstance(g, bmesh.types.BMVert):
            g[mark] = 1
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    for _ in range(40):                                  # a membrane over the hole, its rim rounded off
        bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if v[mark]], factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.verts.layers.int.remove(mark)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("dog_without_own")
    bm.to_mesh(mesh)
    bm.free()
    for material in body.data.materials:
        mesh.materials.append(material)
    return mesh


def composite(part, body, rig):
    """The draft Labrador with this part in place of its own ear or tail, unioned twice:
    exact - Blender's exact boolean, the strict test (it wants clean crossings);
    voxel - the placeholder's own voxel remesh, which is how that dog was fused and what is rendered.
    Returns the rendered object and the three reports (the dog with the hole closed, exact, voxel)."""
    kind = KINDS[part["kind"]]
    verts, faces = [], []
    for side in kind["sides"]:
        flip = side == "R"
        master = [(-x, y, z) if flip else (x, y, z) for x, y, z in part["joints"]]
        m = np.array(fit_matrix(master, dog_chain(rig, part["kind"], "R" if flip else "L")))
        v = part["verts"] * ([-1, 1, 1] if flip else [1, 1, 1])
        faces += [[i + sum(len(x) for x in verts) for i in (f[::-1] if flip else f)] for f in part["faces"]]
        verts.append(v @ m[:3, :3].T + m[:3, 3])
    scene = bpy.context.scene.collection
    tool = bpy.data.objects.new("part_on_dog", mesh_from("part_on_dog", np.concatenate(verts), faces))
    base = bpy.data.objects.new("dog_without_own", without_own(body, kind["hides"]))
    for obj in (tool, base):
        scene.objects.link(obj)
    reports = [solid_report(base.data)]
    boolean = base.modifiers.new("union", "BOOLEAN")
    boolean.operation, boolean.solver, boolean.object = "UNION", "EXACT", tool
    exact = bpy.data.meshes.new_from_object(base.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    reports.append(solid_report(exact))
    bpy.data.meshes.remove(exact)
    base.modifiers.remove(boolean)

    meshes = [base.data, tool.data]
    for obj in (tool, base):
        bpy.data.objects.remove(obj)
    fused = ph.remeshed(scene, meshes, 2)
    reports.append(solid_report(fused, hits=False))       # before the pockets go: a part that missed the dog is a second shell
    ph.drop_inner_shells(fused)
    fused.polygons.foreach_set("use_smooth", [True] * len(fused.polygons))
    result = bpy.data.objects.new("lab_" + part["id"], fused)
    scene.objects.link(result)
    result["k9_eyeball"] = body["k9_eyeball"]
    ph.add_regions_and_colour(result, [], np.zeros((len(fused.vertices), 0)))   # coat, nose and eyes; no bones needed
    return result, reports


# ----------------------------------------------------------------------------------------
def main(args):
    if "--seed" in args:
        return seed(args[args.index("--force") + 1].split(",") if "--force" in args else [])
    look = args[args.index("--look") + 1] if "--look" in args else None
    only = args[args.index("--only") + 1].split(",") if "--only" in args else list(shapes.PARTS)
    renders = look or RENDERS
    if not os.path.exists(BLEND):
        raise k9.K9Error("no parts.blend: run --seed once")
    bpy.ops.wm.open_mainfile(filepath=BLEND)    # read only: nothing below saves it
    parts = [read_part(part_id) for part_id in only]
    studio = ph.studio()
    # Cycles, not the placeholder's EEVEE: EEVEE speckles thin leather that sits in shadow.
    scene = bpy.context.scene
    scene.render.engine, scene.cycles.samples, scene.cycles.use_denoising = "CYCLES", 48, True
    body, rig = load_labrador()
    tall = max((body.matrix_world @ v.co).z for v in body.data.vertices)
    rows = []
    for part in parts:
        part_id = part["id"]
        row = {"id": part_id, "kind": part["kind"], **{k: part[k] for k in ("cageQuads", "cageFaults", "lengthReferenceM", "minThicknessM")}}
        row["part"] = solid_report(part["solid"])
        scale = chain_length(dog_chain(rig, part["kind"], "L")) / part["lengthReferenceM"]
        row["wallMmAt100mmLabrador"] = round(part["minThicknessM"] * scale * PRINT_TALL_MM / tall, 2)
        dog, (row["labradorWithoutOwn"], row["unionExact"], row["unionVoxel"]) = composite(part, body, rig)
        # unionExact is reported, not required: the exact boolean leaves open edges where a hanging
        # ear lies nearly level with the cheek, and the draft dog itself is made by the voxel union.
        row["ok"] = (not part["cageFaults"] and row["part"]["watertight"] and row["part"]["selfHits"] == 0
                     and row["unionVoxel"]["watertight"] and row["wallMmAt100mmLabrador"] >= PRINT_WALL_MM)
        folder = export_item(part, row["wallMmAt100mmLabrador"]) if row["ok"] and not look else None   # a failed part never reaches the catalogue
        render_part(part, renders, studio, folder and os.path.join(folder, "1.png"))
        show_only([dog])
        for view in KINDS[part["kind"]]["views"]:
            render(view, renders, "_" + part_id, studio)
        bpy.data.objects.remove(dog)
        rows.append(row)
        print(json.dumps({"k9": "part", **row}))
    if not look and os.path.exists(REPORT):     # an --only run keeps the other parts' rows
        with open(REPORT, encoding="utf-8") as file:
            kept = [r for r in json.load(file)["parts"] if r["id"] in shapes.PARTS and r["id"] not in only]
        rows = sorted(kept + rows, key=lambda r: list(shapes.PARTS).index(r["id"]))
    report = {"k9": "parts", "blender": bpy.app.version_string, "ok": all(r["ok"] for r in rows), "parts": rows}
    os.makedirs(renders, exist_ok=True)
    with open(os.path.join(look, "parts.report.json") if look else REPORT, "w", encoding="utf-8", newline="\n") as file:
        file.write(json.dumps(report, indent=2) + "\n")
    return report["ok"]


if __name__ == "__main__":
    try:
        ok = main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    except Exception:
        import traceback
        traceback.print_exc()
        ok = False
    sys.stdout.flush()
    sys.exit(0 if ok else 1)
