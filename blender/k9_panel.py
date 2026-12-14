"""
K9 PANEL - one pasted script for the mixo-k9 dog file (Blender 5.2 LTS).

HOW TO USE (in Blender)
  1. Open your dogs .blend. Go to the Scripting tab, press "New" in the Text Editor,
     paste this whole file, press Run (the play button, or Alt+P).
  2. In the 3D View press N. A "K9" tab is in the sidebar.
  3. Buttons, in the order you normally use them:
       Create master rig    - builds the hidden K9_RIG_MASTER skeleton (once per file).
       New dog from master  - asks a breed name, makes collection <Breed> with <Breed>_rig.
       Check                - lists every problem of the active dog in plain words.
       Sync from master     - adds bones the master has and this dog lacks. Never moves any.
       Dog                  - the dropdown lists every dog in the file. Check, Sync and Export act on
                              the dog chosen there, whatever is selected in the 3D View.
       Export / Export all  - writes <out>/<breed>/detail.glb per dog. Refuses a dog with errors. The
                              panel shows the FULL output folder before, and every written file after.
                              A dog is one low-poly mesh with Multires (or Subdivision) then Armature;
                              it is exported as its smooth, detailed surface, baked once per fit shape
                              key (DECISIONS D-MODEL-1).
                              Beside each detail.glb: export-settings.json (every option used, what was
                              baked) and HOW-TO-USE.txt (where the file goes next).
  If this panel ever fails, blender/MANUAL-EXPORT.md (in dogs.blend: Text block README_K9) is the
  same export done by hand, menu by menu.
  Run the script again after editing it: it removes its old self first.
  Restart Blender and it is gone: nothing is installed, no preference is written.
  It changes the scene ONLY when you press a button.

HOW TO USE (command line, same code as the buttons)
  blender -b dogs.blend --python k9_panel.py -- --check Labrador
  blender -b dogs.blend --python k9_panel.py -- --export Labrador --out C:/somewhere
  blender -b dogs.blend --python k9_panel.py -- --export-all --out C:/somewhere
  blender -b --factory-startup --python k9_panel.py -- --selftest [--out C:/somewhere]
  Each prints one line of JSON starting with {"k9": and exits non-zero on failure.

WHICH WAY THE DOG FACES (read before editing the bone table)
  Blender is Z-up. The dog stands on Z = 0 and its NOSE POINTS TO -Y (Blender's "Front" view,
  numpad 1, looks at its face). Its left side is +X, so .L bones have positive X.
  Why -Y and not +Y: the glTF exporter turns Blender (x, y, z) into glTF (x, z, -y), so a
  -Y-facing dog comes out +Y up and facing +Z, which is the forward the glTF spec asks for
  and what the browser expects. A +Y-facing dog would arrive in the app back to front.
  The file is in MILLIMETRES at true size (DECISIONS D-UNITS-1: Unit Scale 0.001, 1 Blender unit = 1 mm).
  The bone table below is written in metres and built x1000. Check refuses any other unit scale.
  Every dog is exactly left/right symmetric at rest (mesh, rig, weights, fit keys); Check refuses
  more than SYMMETRY_TOL mm off, naming the worst vertex or bone.
"""

import argparse
import contextlib
import datetime
import json
import os
import sys
import tempfile
import textwrap
import traceback

import bmesh
import bpy
from mathutils import Matrix, Vector, kdtree

# ----------------------------------------------------------------------------------------
# THE BONE TABLE - the full canine rig (D-RIG-2). One line per bone:
#     (name, parent, head (x, y, z), tail (x, y, z))        metres (built x MM_PER_M), nose to -Y, left = +X
# A line whose name ends in ".L" ALSO makes the mirrored ".R" bone (X flipped), so the two
# sides can never drift apart: edit the left side only. Trap: a parent must be listed
# above its children. Sized for a medium dog, about 0.57 m at the withers (Labrador-ish);
# the bones sit inside the body, so the top of the spine is below 0.57.
# Trap: after rig-1.0.0 is frozen (D-RIG-2) never rename or remove a line; only add.
# ----------------------------------------------------------------------------------------
BONE_TABLE = [
    # -- body centre line
    ("root",            None,           (0, 0.00, 0.00),       (0, -0.10, 0.00)),
    ("pelvis",          "root",         (0, 0.20, 0.50),       (0, 0.30, 0.48)),
    ("spine.01",        "pelvis",       (0, 0.20, 0.50),       (0, 0.08, 0.51)),
    ("spine.02",        "spine.01",     (0, 0.08, 0.51),       (0, -0.04, 0.51)),
    ("spine.03",        "spine.02",     (0, -0.04, 0.51),      (0, -0.14, 0.52)),
    ("spine.04",        "spine.03",     (0, -0.14, 0.52),      (0, -0.22, 0.53)),
    ("neck.01",         "spine.04",     (0, -0.22, 0.53),      (0, -0.29, 0.60)),
    ("neck.02",         "neck.01",      (0, -0.29, 0.60),      (0, -0.35, 0.67)),
    ("head",            "neck.02",      (0, -0.35, 0.67),      (0, -0.45, 0.68)),
    ("snout",           "head",         (0, -0.45, 0.66),      (0, -0.56, 0.63)),
    # -- mouth: jaw hinge, then the tongue chain root to tip
    ("jaw",             "head",         (0, -0.40, 0.630),     (0, -0.54, 0.600)),
    ("tongue.01",       "jaw",          (0, -0.41, 0.625),     (0, -0.44, 0.620)),
    ("tongue.02",       "tongue.01",    (0, -0.44, 0.620),     (0, -0.47, 0.615)),
    ("tongue.03",       "tongue.02",    (0, -0.47, 0.615),     (0, -0.50, 0.610)),
    ("tongue.04",       "tongue.03",    (0, -0.50, 0.610),     (0, -0.53, 0.605)),
    # -- tail chain, root to tip
    ("tail.01",         "pelvis",       (0, 0.30, 0.48),       (0, 0.37, 0.47)),
    ("tail.02",         "tail.01",      (0, 0.37, 0.47),       (0, 0.44, 0.45)),
    ("tail.03",         "tail.02",      (0, 0.44, 0.45),       (0, 0.51, 0.43)),
    ("tail.04",         "tail.03",      (0, 0.51, 0.43),       (0, 0.58, 0.41)),
    ("tail.05",         "tail.04",      (0, 0.58, 0.41),       (0, 0.64, 0.39)),
    # -- eyes and eyelids (left; right is mirrored). The eye's head is the eyeball's centre. Both lids pivot on
    #    the eye's CORNER LINE, which crosses the gaze 7.7 mm ahead of the centre (base mesh v2, face_v2 Traps):
    #    turning about the corners keeps them still and the margins meet in one plane, clear of the ball.
    #    Pivoting at the centre (1b's first try) put the corners 90 deg off the gaze. Trap: the lid heads stay
    #    on the eye bone's line, under one eye radius ahead; tests/guards/base-v2.mjs fails otherwise.
    ("eye.L",           "head",         (0.035, -0.440, 0.685), (0.035, -0.465, 0.685)),
    ("eyelid.upper.L",  "head",         (0.035, -0.4477, 0.685), (0.035, -0.467, 0.697)),
    ("eyelid.lower.L",  "head",         (0.035, -0.4477, 0.685), (0.035, -0.467, 0.673)),
    # -- ear chain, root to tip (drop ear)
    ("ear.01.L",        "head",         (0.060, -0.370, 0.720), (0.085, -0.375, 0.690)),
    ("ear.02.L",        "ear.01.L",     (0.085, -0.375, 0.690), (0.095, -0.385, 0.655)),
    ("ear.03.L",        "ear.02.L",     (0.095, -0.385, 0.655), (0.100, -0.395, 0.620)),
    # -- front leg: shoulder blade, shoulder to elbow, elbow to wrist, wrist to paw, paw
    ("scapula.L",       "spine.04",     (0.070, -0.20, 0.52),  (0.085, -0.27, 0.41)),
    ("upper_arm.L",     "scapula.L",    (0.085, -0.27, 0.41),  (0.085, -0.20, 0.30)),
    ("forearm.L",       "upper_arm.L",  (0.085, -0.20, 0.30),  (0.085, -0.20, 0.12)),
    ("front_pastern.L", "forearm.L",    (0.085, -0.20, 0.12),  (0.085, -0.21, 0.04)),
    ("front_paw.L",     "front_pastern.L", (0.085, -0.21, 0.04), (0.085, -0.26, 0.01)),
    # -- hind leg: hip to stifle (knee), stifle to hock, hock to paw, paw
    ("thigh.L",         "pelvis",       (0.075, 0.24, 0.47),   (0.085, 0.17, 0.30)),
    ("shin.L",          "thigh.L",      (0.085, 0.17, 0.30),   (0.085, 0.31, 0.16)),
    ("hind_pastern.L",  "shin.L",       (0.085, 0.31, 0.16),   (0.085, 0.30, 0.04)),
    ("hind_paw.L",      "hind_pastern.L", (0.085, 0.30, 0.04), (0.085, 0.25, 0.01)),
]

MASTER_NAME = "K9_RIG_MASTER"
MASTER_COLLECTION = "K9_MASTER"
DEFAULT_OUT = "//k9_out"          # "//" means "next to the .blend"
PINNED_BLENDER = (5, 2)           # D-BLENDER-1
DOG_TAG = "k9_dog"                # custom property that marks a collection as a dog
MM_PER_M = 1000.0                 # D-UNITS-1: the file is in mm; BONE_TABLE is in metres
UNIT_SCALE = 0.001                # scene unit scale: 1 Blender unit = 1 mm
SYMMETRY_TOL = 0.01               # mm: the most a vertex, bone end or fit-key move may be off its mirror (weights: 0.01 of 1)
PANEL_VERSION = "2026-12-14.3"    # written into export-settings.json; bump it when the export changes
# Every option the glTF exporter is called with, and why. One table: the call below reads it and
# export-settings.json prints it, so the record can never differ from what was done. filepath and
# collection are added per dog. blender/MANUAL-EXPORT.md lists the same settings as menu items.
GLTF_OPTIONS = {
    "export_format": "GLB",
    "export_yup": True,             # glTF is +Y up
    "export_apply": False,          # Trap: applying modifiers would drop the morph targets (see baked_surface)
    "export_skins": True,
    "export_morph": True,
    "export_attributes": True,      # the _REGION_* attributes a bake adds
    "export_morph_normal": False,   # the app reads morph positions only; normals would double every fit key's bytes
    "export_animations": False,     # detail.glb is the rest dog; poses live in the app
}
# A dog's package id in the app, where it is not its folder name (tools/export-dog.mjs holds the same table).
PACKAGE_IDS = {"labrador": ("labrador-placeholder", "Labrador (draft base mesh)")}
# Blender forgets a pasted script's variables between runs, so the list of classes to
# unregister is kept here. It lives in memory only: not in the .blend, not in preferences.
SESSION_KEY = "k9_panel_registered_classes"


class K9Error(Exception):
    """A refusal with a plain-words message for the owner."""


def expand_bone_table():
    """BONE_TABLE with every .L line followed by its mirrored .R line."""
    flip = lambda p: (-p[0], p[1], p[2])
    side = lambda n: n[:-2] + ".R" if n and n.endswith(".L") else n
    mm = lambda p: tuple(x * MM_PER_M for x in p)
    out = []
    for name, parent, head, tail in ((n, p, mm(h), mm(t)) for n, p, h, t in BONE_TABLE):
        out.append((name, parent, head, tail))
        if name.endswith(".L"):
            out.append((side(name), side(parent), flip(head), flip(tail)))
    return out


# ----------------------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------------------
def ensure_object_mode():
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")


@contextlib.contextmanager
def edit_bones(obj):
    """Edit Mode on one armature, then put visibility and the active object back.
    Trap: Blender cannot enter Edit Mode on a hidden object, and the master IS hidden."""
    layer = bpy.context.view_layer
    layer.update()   # Trap: an object linked a moment ago is not in the view layer until this
    if obj.name not in layer.objects:
        raise K9Error(f"'{obj.name}' is not in this scene's view layer, so it cannot be edited.")
    ensure_object_mode()
    was_hidden, was_active = obj.hide_get(), layer.objects.active
    obj.hide_set(False)
    layer.objects.active = obj
    try:
        try:
            bpy.ops.object.mode_set(mode="EDIT")
        except RuntimeError:
            raise K9Error(f"Cannot edit '{obj.name}'. Un-hide it and its collection, then try again.")
        yield obj.data.edit_bones
    finally:
        if obj.mode == "EDIT":
            bpy.ops.object.mode_set(mode="OBJECT")
        obj.hide_set(was_hidden)
        layer.objects.active = was_active


def get_master():
    obj = bpy.data.objects.get(MASTER_NAME)
    return obj if obj and obj.type == "ARMATURE" else None


def dog_collections():
    return [c for c in bpy.context.scene.collection.children_recursive if c.get(DOG_TAG)]


def find_dog(name):
    for coll in dog_collections():
        if coll.name == name:
            return coll
    raise K9Error(f"No dog collection named '{name}'. Dogs in this file: "
                  f"{', '.join(c.name for c in dog_collections()) or 'none'}.")


def dog_of(obj):
    return next((c for c in dog_collections() if obj.name in c.all_objects), None)


def active_dog(context):
    """The dog the buttons act on: the one chosen in the panel's Dog dropdown; if none is chosen (the
    script was only just run), the active collection, else the active object's dog."""
    chosen = getattr(context.scene, "k9_dog", "")
    for coll in dog_collections():
        if coll.name == chosen:
            return coll
    coll = context.collection
    if coll and coll.get(DOG_TAG):
        return coll
    return dog_of(context.active_object) if context.active_object else None


def dog_rig(coll):
    obj = coll.all_objects.get(coll.name + "_rig")
    return obj if obj and obj.type == "ARMATURE" else None


def parent_map(rig):
    return {b.name: (b.parent.name if b.parent else None) for b in rig.data.bones}


def guess_renamed(master, rig):
    """{master bone name: dog bone name} for bones that look renamed in the dog.
    shortcut: 'same parent, nearest head' is a guess, not proof; a helper bone added beside
    a truly deleted bone is misread as a rename. Upgrade to stored bone ids if it bites."""
    m, d = parent_map(master), parent_map(rig)
    missing = [n for n in m if n not in d]
    renamed = {}
    for extra in (n for n in d if n not in m):
        same_parent = [n for n in missing if m[n] == d[extra] and n not in renamed]
        if same_parent:
            head = rig.data.bones[extra].head_local
            nearest = min(same_parent, key=lambda n: (master.data.bones[n].head_local - head).length)
            renamed[nearest] = extra
    return renamed


# ----------------------------------------------------------------------------------------
# Button 1: Create master rig
# ----------------------------------------------------------------------------------------
def create_master():
    if bpy.data.objects.get(MASTER_NAME):
        raise K9Error(f"'{MASTER_NAME}' already exists. Edit it, or delete it first to rebuild it.")
    scene = bpy.context.scene
    coll = bpy.data.collections.get(MASTER_COLLECTION) or bpy.data.collections.new(MASTER_COLLECTION)
    if coll not in scene.collection.children_recursive:
        scene.collection.children.link(coll)
    master = bpy.data.objects.new(MASTER_NAME, bpy.data.armatures.new(MASTER_NAME))
    coll.objects.link(master)
    with edit_bones(master) as bones:
        for name, parent, head, tail in expand_bone_table():
            bone = bones.new(name)
            bone.head, bone.tail = head, tail
            if parent:
                bone.parent = bones[parent]   # KeyError here = parent listed below its child
                # Connected bones move together when the owner fits the rig to a new breed.
                bone.use_connect = (bone.head - bone.parent.tail).length < 1e-6
            # Same roll rule for every bone so left and right axes mirror: bone Z looks up,
            # except near-vertical bones (legs), whose Z looks forward.
            vertical = abs(bone.y_axis.z) > 0.9
            bone.align_roll(Vector((0, -1, 0)) if vertical else Vector((0, 0, 1)))
    master.hide_set(True)   # hidden so nobody skins a mesh to the master by accident
    return master


# ----------------------------------------------------------------------------------------
# Button 2: New dog from master
# ----------------------------------------------------------------------------------------
def new_dog(breed):
    breed = breed.strip()
    master = get_master()
    if not master:
        raise K9Error("There is no master rig yet. Press 'Create master rig' first.")
    if not breed or breed == MASTER_COLLECTION:
        raise K9Error("Type a breed name, for example Labrador.")
    if bpy.data.collections.get(breed) or bpy.data.objects.get(breed + "_rig"):
        raise K9Error(f"'{breed}' or '{breed}_rig' already exists. Pick another name.")
    coll = bpy.data.collections.new(breed)
    coll[DOG_TAG] = True
    bpy.context.scene.collection.children.link(coll)
    rig = master.copy()
    # Trap: Object.copy() SHARES the armature data; without this line, moving a bone in one
    # dog would move it in the master and in every other dog.
    rig.data = master.data.copy()
    rig.name = rig.data.name = breed + "_rig"
    coll.objects.link(rig)
    return coll


# ----------------------------------------------------------------------------------------
# Button 3: Check. Returns a list of problems; level "error" blocks export, "warning" does not.
# ----------------------------------------------------------------------------------------
def check_dog(coll):
    problems = []

    def add(code, level, obj, text, fix):
        problems.append({"code": code, "level": level, "object": obj.name if obj else None,
                         "text": text, "fix": fix})

    units = bpy.context.scene.unit_settings
    if units.system != "METRIC" or abs(units.scale_length - UNIT_SCALE) > 1e-9:
        add("UNIT_SCALE", "error", None,
            f"Scene units are {units.system} with Unit Scale {units.scale_length:g}; they must be Metric, {UNIT_SCALE:g} (1 unit = 1 mm).",
            f"Scene Properties > Units: Unit System Metric, Unit Scale {UNIT_SCALE:g}. Trap: changing it does not resize the dog; "
            "a dog modelled in metres must be scaled x1000 first (blender/to_mm.py).")
    elif units.length_unit != "MILLIMETERS":
        add("UNIT_DISPLAY", "warning", None, "Lengths are not displayed in millimetres.",
            "Scene Properties > Units: Length Millimeters.")
    if bpy.app.version[:2] != PINNED_BLENDER:
        add("BLENDER_VERSION", "warning", None,
            f"This is Blender {bpy.app.version_string}; the pinned version is {PINNED_BLENDER[0]}.{PINNED_BLENDER[1]} LTS.",
            "Export from the pinned Blender, or the package validator will reject the build.")

    master, rig = get_master(), dog_rig(coll)
    if not master:
        add("MASTER_MISSING", "error", None, f"The master rig '{MASTER_NAME}' is missing, so bones cannot be compared.",
            "Press 'Create master rig' (or append it from a backup).")
    if not rig:
        found = [o.name for o in coll.all_objects if o.type == "ARMATURE"]
        add("RIG_MISSING", "error", None,
            f"Collection '{coll.name}' has no armature named '{coll.name}_rig'"
            + (f" (found: {', '.join(found)})." if found else "."),
            f"Rename the dog's armature to '{coll.name}_rig', or make the dog again with 'New dog from master'.")
    if rig and master and rig.data == master.data:
        add("RIG_LINKED", "error", rig, f"'{rig.name}' shares its bones with the master instead of owning a copy.",
            "Select it, then Object > Relations > Make Single User > Object & Data.")
    elif rig and master:
        m, d = parent_map(master), parent_map(rig)
        renamed = guess_renamed(master, rig)
        back = {dog_name: master_name for master_name, dog_name in renamed.items()}
        for name, dog_name in renamed.items():
            add("BONE_RENAMED", "error", rig, f"Bone '{name}' looks renamed to '{dog_name}'.",
                f"Rename '{dog_name}' back to '{name}' (or delete it if it is a stray bone, then Sync).")
        for name in m:
            if name not in d and name not in renamed:
                add("BONE_MISSING", "error", rig, f"Bone '{name}' is in the master but not in '{rig.name}'.",
                    "Press 'Sync from master' to add it.")
            elif name in d and back.get(d[name], d[name]) != m[name]:
                add("BONE_PARENT", "error", rig,
                    f"Bone '{name}' has parent '{d[name]}' but the master says '{m[name]}'.",
                    f"In Edit Mode select '{name}', then '{m[name]}', Ctrl+P > Keep Offset (clear with Alt+P if none).")
        for name in d:
            if name not in m and name not in back:
                add("BONE_EXTRA", "error", rig, f"Bone '{name}' is in '{rig.name}' but not in the master.",
                    "Delete it, or add it to the master first if every breed should have it.")
    if rig and any(abs(s - 1.0) > 1e-4 for s in rig.scale):
        add("SCALE_UNAPPLIED", "error", rig, f"'{rig.name}' has object scale {tuple(round(s, 4) for s in rig.scale)}.",
            "Select it, Ctrl+A > Scale.")

    meshes = [o for o in coll.all_objects if o.type == "MESH"]
    if not meshes:
        add("MESH_MISSING", "error", None, f"Collection '{coll.name}' has no mesh.",
            "Move or import the dog's detail mesh into this collection.")
    for obj in meshes:
        if rig and obj.parent != rig:
            add("MESH_NOT_PARENTED", "error", obj, f"Mesh '{obj.name}' is not parented to '{rig.name}'.",
                "Select the mesh, then the rig, Ctrl+P > Armature Deform (keeps existing weights).")
        if rig and not any(md.type == "ARMATURE" and md.object == rig for md in obj.modifiers):
            add("MESH_NO_ARMATURE", "error", obj, f"Mesh '{obj.name}' has no Armature modifier pointing at '{rig.name}'.",
                f"Add an Armature modifier and set its Object to '{rig.name}'.")
        if any(abs(s - 1.0) > 1e-4 for s in obj.scale):
            add("SCALE_UNAPPLIED", "error", obj, f"Mesh '{obj.name}' has object scale {tuple(round(s, 4) for s in obj.scale)}.",
                "Select it, Ctrl+A > Scale.")
        # Watertight-manifold (D-LABEL-1) on the stored mesh, modifiers off, as it is exported.
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        open_edges = sum(e.is_boundary for e in bm.edges)
        bad_edges = sum(not e.is_manifold and not e.is_boundary for e in bm.edges)
        flipped = sum(e.is_manifold and not e.is_contiguous for e in bm.edges)
        faces = len(bm.faces)
        bm.free()
        how = "Edit Mode > Select > Select All by Trait > Non Manifold shows them."
        if not faces:
            add("MESH_EMPTY", "error", obj, f"Mesh '{obj.name}' has no faces.", "Put the dog's surface in it, or delete it.")
        if open_edges:
            add("MESH_OPEN", "error", obj, f"Mesh '{obj.name}' is not watertight: {open_edges} boundary edges (holes).",
                how + " Fill the holes.")
        if bad_edges:
            add("MESH_NON_MANIFOLD", "error", obj,
                f"Mesh '{obj.name}' has {bad_edges} non-manifold edges (loose wire, or more than two faces on an edge).",
                how + " Remove inner faces and loose edges.")
        if flipped:
            add("MESH_FLIPPED", "error", obj, f"Mesh '{obj.name}' has faces pointing the wrong way ({flipped} edges disagree).",
                "Edit Mode > select all > Mesh > Normals > Recalculate Outside.")
    for obj in meshes:
        for code, text in symmetry_faults(obj, rig):
            add(code, "error", obj, text, "Edit it with X-mirror and Topology Mirror on, or Mesh > Symmetrize (weights: "
                "Weight Paint > Weights > Mirror). make_dog.py builds every dog symmetric.")
    return problems


def mirror_name(name):
    """ear.01.L <-> ear.01.R, region.ear-own.L <-> region.ear-own.R; a centre name stays."""
    return name[:-2] + {".L": ".R", ".R": ".L"}[name[-2:]] if name.endswith((".L", ".R")) else name


def symmetry_faults(obj, rig):
    """[(code, text)] for every way the dog at rest is off its mirror across X = 0 by more than SYMMETRY_TOL
    (D-UNITS-1 mm): the stored mesh, each fit key's move, the weights, the rig's bone ends and rolls.
    Why a check: the owner edits with X-mirror and Topology Mirror, which need an exact mirror to find each
    vertex's partner; an off-symmetric dog prints and poses lopsided. Trap: pairs are found by the nearest
    mirrored vertex, so only a dog symmetric to within ~1 mm gets its weights and keys checked (else the
    mesh fault is the one to fix first)."""
    out = []
    mesh = obj.data
    if mesh.vertices:
        tree = kdtree.KDTree(len(mesh.vertices))
        for v in mesh.vertices:
            tree.insert(v.co, v.index)
        tree.balance()
        pairs, worst = [], (0.0, -1)
        for v in mesh.vertices:
            co, j, dist = tree.find(Vector((-v.co.x, v.co.y, v.co.z)))
            pairs.append(j)
            worst = max(worst, (dist, v.index))
        if worst[0] > SYMMETRY_TOL:
            co = mesh.vertices[worst[1]].co
            out.append(("ASYM_MESH", f"Mesh '{obj.name}' is not left/right symmetric: vertex {worst[1]} at "
                        f"({co.x:.2f}, {co.y:.2f}, {co.z:.2f}) mm is {worst[0]:.3f} mm off its mirror (allowed {SYMMETRY_TOL} mm)."))
        elif len(set(pairs)) == len(pairs):
            keys = [k for k in (mesh.shape_keys.key_blocks if mesh.shape_keys else []) if k.name.startswith("fit.")]
            basis = [v.co for v in mesh.vertices]
            for key in keys:
                bad = max(((Vector((-(key.data[i].co - basis[i]).x, *(key.data[i].co - basis[i]).yz)) - (key.data[j].co - basis[j])).length, i)
                          for i, j in enumerate(pairs))
                if bad[0] > SYMMETRY_TOL:
                    out.append(("ASYM_KEY", f"Fit key '{key.name}' moves vertex {bad[1]} {bad[0]:.3f} mm differently from its mirror."))
            groups = {g.index: g.name for g in obj.vertex_groups}
            index = {g.name: g.index for g in obj.vertex_groups}
            held = [{groups[g.group]: g.weight for g in v.groups} for v in mesh.vertices]
            bad = max(((abs(w - held[j].get(mirror_name(name), 0.0)), i, name) for i, j in enumerate(pairs) for name, w in held[i].items()
                       if mirror_name(name) in index), default=(0.0, -1, ""))
            if bad[0] > SYMMETRY_TOL:
                out.append(("ASYM_WEIGHTS", f"Weight of '{bad[2]}' on vertex {bad[1]} differs by {bad[0]:.3f} from '{mirror_name(bad[2])}' on its mirror vertex."))
    if rig:
        flip = lambda p: Vector((-p.x, p.y, p.z))
        worst = (0.0, "")
        for bone in rig.data.bones:
            other = rig.data.bones.get(mirror_name(bone.name))
            if not other:
                continue
            length = max(bone.length, 1.0)
            off = max((flip(bone.head_local) - other.head_local).length, (flip(bone.tail_local) - other.tail_local).length,
                      length * (flip(bone.z_axis) - other.z_axis).length)      # the roll, as how far the bone's Z end swings
            worst = max(worst, (off, bone.name))
        if worst[0] > SYMMETRY_TOL:
            out.append(("ASYM_RIG", f"Bone '{worst[1]}' is {worst[0]:.3f} mm off the mirror of '{mirror_name(worst[1])}' (head, tail or roll)."))
    return out


def errors_of(problems):
    return [p for p in problems if p["level"] == "error"]


# ----------------------------------------------------------------------------------------
# Button 4: Sync from master. Adds, never moves or deletes.
# ----------------------------------------------------------------------------------------
def sync_from_master(coll):
    """Returns (added bone names, skipped {master name: dog name} that look renamed)."""
    master, rig = get_master(), dog_rig(coll)
    if not master or not rig:
        raise K9Error(f"Sync needs both '{MASTER_NAME}' and '{coll.name}_rig'. Press Check to see which is missing.")
    renamed = guess_renamed(master, rig)   # a renamed bone must not come back as a duplicate
    have = set(rig.data.bones.keys())
    todo = sorted((b for b in master.data.bones if b.name not in have and b.name not in renamed),
                  key=lambda b: len(b.parent_recursive))   # parents before children
    if not todo:
        return [], renamed
    with edit_bones(rig) as bones:
        for src in todo:
            new = bones.new(src.name)
            place = Matrix.Identity(4)
            if src.parent:
                parent = bones[renamed.get(src.parent.name, src.parent.name)]
                # Put the bone where it sits relative to its parent in the master, scaled by
                # how much longer or shorter this dog's parent bone is than the master's.
                size = parent.length / src.parent.length
                place = parent.matrix @ Matrix.Diagonal((size, size, size, 1)) @ src.parent.matrix_local.inverted()
                new.parent = parent
            new.head, new.tail = place @ src.head_local, place @ src.tail_local
            new.align_roll(place.to_3x3() @ src.z_axis)
            new.use_connect = src.use_connect and src.parent is not None
    return [b.name for b in todo], renamed


# ----------------------------------------------------------------------------------------
# Button 5: Export
# ----------------------------------------------------------------------------------------
def resolve_out_dir(out):
    out = out or DEFAULT_OUT
    if out.startswith("//") and not bpy.data.filepath:
        raise K9Error(f"The output folder '{out}' is relative to the .blend, but the file is not saved yet. "
                      "Save the file, or choose a full folder path.")
    return os.path.abspath(bpy.path.abspath(out))


def breed_folder(name):
    return name.strip().lower().replace(" ", "-")   # 'Great Dane' -> 'great-dane', like breeds.json ids


def backup_blend():
    """A dated copy next to the .blend: one bad save would otherwise touch every dog."""
    if not bpy.data.filepath:
        return None
    stem = os.path.splitext(bpy.data.filepath)[0]
    path = f"{stem}.backup-{datetime.datetime.now():%Y%m%d-%H%M%S}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)   # copy=True: the open file stays the open file
    return path


def is_cage(obj):
    # Multires is a cage with a detail layer (make_labrador_cage.add_detail): the same base mesh, smoothed AND displaced.
    return obj.type == "MESH" and any(md.type in ("SUBSURF", "MULTIRES") and md.show_viewport for md in obj.modifiers)


def baked_surface(obj):
    """A cage's smooth surface as a new plain mesh object: Subdivision (or Multires, with its detail)
    applied, skin weights and every shape key kept. The cage itself is not changed. The caller removes the object when done.
    Why by hand: the glTF exporter can apply modifiers, but then it drops every shape key. So the
    surface is evaluated once per key (that key at 1, the rest at 0) and the results, which share
    one topology, become the baked mesh's keys.
    Trap: it uses the VIEWPORT subdivision level, the one the owner is looking at.
    Trap: it is read at REST. The Armature modifier is switched off while it is read, or a posed rig
    would be baked in."""
    keys = obj.data.shape_keys.key_blocks[1:] if obj.data.shape_keys else []
    was = [(k, k.value, k.mute) for k in keys] + [(md, md.show_viewport) for md in obj.modifiers if md.type == "ARMATURE"]
    solo, obj.show_only_shape_key = obj.show_only_shape_key, False

    def surface(only=None):
        for k in keys:
            k.value, k.mute = (1.0 if k == only else 0.0), False
        depsgraph = bpy.context.evaluated_depsgraph_get()   # after the values change, so it sees them
        return bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph), preserve_all_data_layers=True, depsgraph=depsgraph)

    try:
        for md in obj.modifiers:
            if md.type == "ARMATURE":
                md.show_viewport = False                    # the rest surface, not the posed one
        mesh = surface()
        moved = []
        for k in keys:
            shot = surface(k)
            moved.append([v.co.copy() for v in shot.vertices])
            bpy.data.meshes.remove(shot)
    finally:
        obj.show_only_shape_key = solo
        for thing, *state in was:
            if len(state) == 2:
                thing.value, thing.mute = state
            else:
                thing.show_viewport = state[0]
    baked = bpy.data.objects.new(obj.name + "_surface", mesh)
    baked.parent, baked.matrix_world = obj.parent, obj.matrix_world.copy()
    for group in obj.vertex_groups:                         # same order, so the mesh's weight indices still fit
        baked.vertex_groups.new(name=group.name)
    # Marking regions (region.mark.chest ...) go out as glTF vertex attributes, _REGION_MARK_CHEST:
    # the exporter writes custom attributes whose name starts with "_", and only bone groups as skin.
    # So do a dog's own ears and tail (region.ear-own.L, region.tail-own): what a swapped part replaces.
    for group in obj.vertex_groups:
        if group.name.startswith(("region.mark.", "region.ear-own.", "region.tail-own")):
            weights = [next((g.weight for g in v.groups if g.group == group.index), 0.0) for v in mesh.vertices]
            name = "_" + "".join(c if c.isalnum() else "_" for c in group.name).upper()
            mesh.attributes.new(name, "FLOAT", "POINT").data.foreach_set("value", weights)
    for md in obj.modifiers:
        if md.type == "ARMATURE":
            baked.modifiers.new(md.name, "ARMATURE").object = md.object
    if keys:
        baked.shape_key_add(name=obj.data.shape_keys.key_blocks[0].name)
        for k, points in zip(keys, moved):
            new = baked.shape_key_add(name=k.name)
            new.data.foreach_set("co", [x for p in points for x in p])
            new.slider_min, new.slider_max, new.value = k.slider_min, k.slider_max, k.value
    return baked


@contextlib.contextmanager
def surfaces_for_export(coll):
    """While exporting, every cage in the dog (a low-poly mesh with Subdivision or Multires) is
    swapped for its baked surface; then put back (DECISIONS D-MODEL-1).
    Trap: every bake is made BEFORE anything is unlinked: a mesh out of the scene is not evaluated."""
    swapped = [(obj, list(obj.users_collection), baked_surface(obj)) for obj in list(coll.all_objects) if is_cage(obj)]
    try:
        for obj, homes, baked in swapped:
            for home in homes:
                home.objects.link(baked)
                home.objects.unlink(obj)
        yield [{"object": obj.name, "how": "baked: Subdivision or Multires applied, once per shape key"} for obj, homes, baked in swapped]
    finally:
        for obj, homes, baked in swapped:
            for home in homes:
                if obj.name not in home.objects:
                    home.objects.link(obj)
            mesh = baked.data
            bpy.data.objects.remove(baked)
            bpy.data.meshes.remove(mesh)


def export_dogs(colls, out, backup=False):
    """Check then export each dog. Returns the report the CLI prints and the panel shows."""
    report = {"k9": "export", "ok": bool(colls), "out": resolve_out_dir(out), "backup": None, "dogs": []}
    ensure_object_mode()
    if backup:
        report["backup"] = backup_blend()
    for coll in colls:
        problems = check_dog(coll)
        entry = {"breed": coll.name, "ok": not errors_of(problems), "file": None, "problems": problems}
        report["dogs"].append(entry)
        if not entry["ok"]:
            report["ok"] = False
            continue
        path = os.path.join(report["out"], breed_folder(coll.name), "detail.glb")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with surfaces_for_export(coll) as baked:   # each cage's smooth (and detailed) surface stands in while the file is written
            objects = sorted(o.name for o in coll.all_objects)
            bpy.ops.export_scene.gltf(filepath=path, collection=coll.name, **GLTF_OPTIONS)   # this dog only; no selection is changed
        entry["file"] = path
        entry["notes"] = write_export_notes(coll, path, objects, baked)
    return report


def write_export_notes(coll, glb, objects, baked):
    """Beside a detail.glb: export-settings.json (what was done, exactly) and HOW-TO-USE.txt (what to do
    with the file next), so an export can be understood and repeated by a person with no other help.
    Returns the two paths."""
    folder = os.path.dirname(glb)
    name = breed_folder(coll.name)
    package_id, title = PACKAGE_IDS.get(name, (name, f"{coll.name} (draft)"))
    settings = os.path.join(folder, "export-settings.json")
    with open(settings, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"dog": coll.name, "file": glb, "exportedAt": datetime.datetime.now().isoformat(timespec="seconds"),
                   "blend": bpy.data.filepath, "blender": bpy.app.version_string, "panel": PANEL_VERSION,
                   "gltfExporter": {"operator": "bpy.ops.export_scene.gltf", "collection": coll.name, **GLTF_OPTIONS},
                   "objectsExported": objects, "bakedOrSwapped": baked, "packageId": package_id, "packageTitle": title}, f, indent=2)
        f.write("\n")
    how = os.path.join(folder, "HOW-TO-USE.txt")
    with open(how, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"""{coll.name}: exported {datetime.datetime.now():%Y-%m-%d %H:%M} by the K9 panel {PANEL_VERSION}

This folder:  {folder}
  detail.glb            the dog the app loads (skin, 50 bones, fit shape keys, marking regions)
  export-settings.json  every exporter option used and what was baked
  breed.json            (if present) the ear and tail part a new dog of this breed starts with

To put it in the app (from the mixo-k9 folder, in a terminal):
  1. The folder must be  blender/placeholder/k9_out/{name}/  . If you exported somewhere else, copy
     detail.glb (and breed.json) there.
  2. Either, in one step (exports again from the saved dogs.blend, then packages):
         npm run export:dog -- "{coll.name}" --replace
     or package this folder as it is:
         npm run package:breed -- blender/placeholder/k9_out/{name} --id {package_id} --title "{title}"
     If that refuses with "topologyRevision changed", the dog has new triangles: use the first
     command (it deletes the old draft first), or see breeds/README.md.
  3. npm test

Trap: Blender exports the file ON DISK only in the command-line way. From the panel it exports what
is open, saved or not. Trap: do not rename detail.glb.
The whole export by hand, if the panel is broken: blender/MANUAL-EXPORT.md (in dogs.blend: Text block README_K9).
""")
    return [settings, how]


# ----------------------------------------------------------------------------------------
# The panel and its buttons. Operators only call the functions above.
# ----------------------------------------------------------------------------------------
LAST = {"title": "", "problems": [], "notes": []}   # what the panel shows; memory only


def show(title, problems=(), notes=()):
    LAST.update(title=title, problems=list(problems), notes=list(notes))


def select_faulty(context, problems):
    """Select the first problem's object so the owner sees where to look."""
    name = next((p["object"] for p in problems if p["object"]), None)
    obj = context.view_layer.objects.get(name) if name else None
    if obj:
        for other in context.selected_objects:
            other.select_set(False)
        obj.hide_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj


class K9Operator(bpy.types.Operator):
    """Shared: run the button's work, turn a K9Error into a message instead of a traceback."""
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        try:
            self.report({"INFO"}, self.work(context) or "Done.")
            return {"FINISHED"}
        except K9Error as err:
            show("Refused", notes=[str(err)])
            self.report({"ERROR"}, str(err))
            return {"CANCELLED"}

    def need_dog(self, context):
        coll = active_dog(context)
        if not coll:
            raise K9Error("No active dog. Click a dog's collection in the Outliner, or one of its objects.")
        return coll


class K9_OT_create_master(K9Operator):
    bl_idname = "k9.create_master"
    bl_label = "Create master rig"
    bl_description = f"Build the hidden {MASTER_NAME} from the bone table in the script"

    def work(self, context):
        master = create_master()
        show("Master rig created", notes=[f"{len(master.data.bones)} bones, hidden in collection {MASTER_COLLECTION}."])
        return f"Created {MASTER_NAME} with {len(master.data.bones)} bones."


class K9_OT_new_dog(K9Operator):
    bl_idname = "k9.new_dog"
    bl_label = "New dog from master"
    bl_description = "Make a collection for a breed with its own copy of the master rig"
    breed: bpy.props.StringProperty(name="Breed name")

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def work(self, context):
        coll = new_dog(self.breed)
        show(f"New dog: {coll.name}", notes=[f"Put the mesh in collection '{coll.name}' and skin it to '{coll.name}_rig'."])
        return f"Created dog '{coll.name}'."


class K9_OT_check(K9Operator):
    bl_idname = "k9.check"
    bl_label = "Check"
    bl_description = "List every problem of the active dog and select the faulty object"

    def work(self, context):
        coll = self.need_dog(context)
        ensure_object_mode()   # Trap: in Edit Mode the stored mesh is stale, so the check would lie
        problems = check_dog(coll)
        show(f"Check: {coll.name}", problems, [] if problems else ["No problems. Ready to export."])
        select_faulty(context, problems)
        return f"{coll.name}: {len(errors_of(problems))} errors, {len(problems) - len(errors_of(problems))} warnings."


class K9_OT_sync(K9Operator):
    bl_idname = "k9.sync"
    bl_label = "Sync from master"
    bl_description = "Add bones the master has and this dog lacks. Never moves or deletes a bone"

    def work(self, context):
        coll = self.need_dog(context)
        added, renamed = sync_from_master(coll)
        notes = [f"Added {len(added)}: {', '.join(added)}" if added else "Nothing to add: the dog has every master bone."]
        notes += [f"Skipped '{m}': looks renamed to '{d}'. Rename it back." for m, d in renamed.items()]
        show(f"Sync: {coll.name}", notes=notes)
        return notes[0]


class K9_OT_export(K9Operator):
    bl_idname = "k9.export"
    bl_label = "Export"
    bl_description = "Write <out>/<breed>/detail.glb for each dog that passes Check"
    bl_options = {"REGISTER"}   # files on disk cannot be undone
    everything: bpy.props.BoolProperty()

    def work(self, context):
        colls = dog_collections() if self.everything else [self.need_dog(context)]   # the Dog dropdown, never the selection
        if not colls:
            raise K9Error("There are no dogs in this file yet. Use 'New dog from master'.")
        report = export_dogs(colls, context.scene.k9_out_dir, backup=self.everything)
        notes = [f"Output folder: {report['out']}"]
        notes += [f"{d['breed']}: {'exported to ' + d['file'] + ' (with export-settings.json and HOW-TO-USE.txt)' if d['ok'] else 'REFUSED, fix the errors below'}"
                  for d in report["dogs"]]
        if report["backup"]:
            notes.append(f"Backup: {report['backup']}")
        refused = [d for d in report["dogs"] if not d["ok"]]
        show("Export", refused[0]["problems"] if refused else [], notes)
        if refused:
            select_faulty(context, refused[0]["problems"])
            raise_names = ", ".join(d["breed"] for d in refused)
            self.report({"WARNING"}, f"Not exported (failed Check): {raise_names}")
        return f"Exported {len(report['dogs']) - len(refused)} of {len(report['dogs'])} dogs."


class K9_PT_panel(bpy.types.Panel):
    bl_idname = "K9_PT_panel"
    bl_label = "K9 dogs"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "K9"

    def draw(self, context):
        layout = self.layout
        dog = active_dog(context)
        layout.operator("k9.create_master", icon="ARMATURE_DATA")
        layout.operator("k9.new_dog", icon="COLLECTION_NEW")
        layout.separator()
        layout.prop(context.scene, "k9_dog", icon="OUTLINER_COLLECTION")
        if not dog:
            layout.label(text="No dog in this file yet.")
        layout.operator("k9.check", icon="CHECKMARK")
        layout.operator("k9.sync", icon="FILE_REFRESH")
        layout.separator()
        layout.prop(context.scene, "k9_out_dir")
        try:
            self.wrapped(layout, f"Writes to: {os.path.join(resolve_out_dir(context.scene.k9_out_dir), breed_folder(dog.name) if dog else '<dog>', 'detail.glb')}")
        except K9Error as err:                               # an unsaved file has no "next to the .blend"
            self.wrapped(layout, str(err), "ERROR")
        row = layout.row(align=True)
        row.operator("k9.export", text=f"Export {dog.name}" if dog else "Export", icon="EXPORT").everything = False
        row.operator("k9.export", text="Export all").everything = True
        if not LAST["title"]:
            return
        box = layout.box()
        box.label(text=LAST["title"])
        for note in LAST["notes"]:
            self.wrapped(box, note)
        for p in LAST["problems"]:
            col = box.column(align=True)
            self.wrapped(col, f"{p['code']}: {p['text']}", "ERROR" if p["level"] == "error" else "INFO")
            self.wrapped(col, "Fix: " + p["fix"])

    @staticmethod
    def wrapped(layout, text, icon="NONE"):
        # Panels do not wrap text; cut it into lines ourselves.
        for i, line in enumerate(textwrap.wrap(text, 46)):
            layout.label(text=line, icon=icon if i == 0 else "NONE")


DOG_ITEMS = []   # Trap: Blender keeps no reference to the strings of a dynamic enum; without this list the names turn to garbage


def dog_items(self, context):
    DOG_ITEMS[:] = [(c.name, c.name, f"Collection '{c.name}'") for c in dog_collections()]
    return DOG_ITEMS


CLASSES = (K9_OT_create_master, K9_OT_new_dog, K9_OT_check, K9_OT_sync, K9_OT_export, K9_PT_panel)


def unregister():
    """Remove a previous run of this script: by the stored class list, then by name in case
    the list was lost (that is the 'already registered' case)."""
    stale = list(bpy.app.driver_namespace.pop(SESSION_KEY, []))
    stale += [getattr(bpy.types, c.__name__) for c in CLASSES if hasattr(bpy.types, c.__name__)]
    for cls in reversed(stale):
        try:
            bpy.utils.unregister_class(cls)
        except RuntimeError:
            pass   # already gone
    for prop in ("k9_out_dir", "k9_dog"):
        if hasattr(bpy.types.Scene, prop):
            delattr(bpy.types.Scene, prop)


def register():
    unregister()
    bpy.types.Scene.k9_out_dir = bpy.props.StringProperty(
        name="Output folder", subtype="DIR_PATH", default=DEFAULT_OUT,
        description="Dogs are written to <this folder>/<breed>/detail.glb. // means next to the .blend")
    bpy.types.Scene.k9_dog = bpy.props.EnumProperty(
        name="Dog", items=dog_items, description="The dog that Check, Sync and Export act on: every dog collection in this file")
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.app.driver_namespace[SESSION_KEY] = CLASSES


# ----------------------------------------------------------------------------------------
# Self test: blender -b --factory-startup --python k9_panel.py -- --selftest
# ----------------------------------------------------------------------------------------
def add_test_mesh(coll, rig, name="selftest_body"):
    """A closed box around the trunk, skinned to spine.02, with one morph target."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 20, 450)) @ Matrix.Diagonal((200, 500, 250, 1)))   # mm
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    coll.objects.link(obj)
    obj.parent = rig
    obj.modifiers.new("Armature", "ARMATURE").object = rig
    obj.vertex_groups.new(name="spine.02").add(range(len(mesh.vertices)), 1.0, "REPLACE")
    obj.shape_key_add(name="Basis")
    obj.shape_key_add(name="selftest_morph").data[0].co.z += 20
    return obj


def selftest(out):
    steps = []

    def step(name, ok, detail=""):
        steps.append({"step": name, "ok": bool(ok), "detail": str(detail)})

    def refuses(fn, *args):
        try:
            fn(*args)
        except K9Error:
            return True
        return False

    units = bpy.context.scene.unit_settings
    units.system, units.scale_length, units.length_unit = "METRIC", UNIT_SCALE, "MILLIMETERS"   # D-UNITS-1, as dogs.blend
    names = [b[0] for b in expand_bone_table()]
    master = create_master()
    step("master has every table bone, each with its parent",
         {b.name: (b.parent.name if b.parent else None) for b in master.data.bones}
         == {n: p for n, p, _, _ in expand_bone_table()}, len(master.data.bones))
    step("left and right mirror", all(
        abs(master.data.bones[n].head_local.x + master.data.bones[n[:-2] + ".R"].head_local.x) < 1e-3
        for n in names if n.endswith(".L")))
    step("second master refused", refuses(create_master))

    good = new_dog("Selftest")
    rig = dog_rig(good)
    step("dog owns its bones", rig and rig.data != master.data)
    step("duplicate dog refused", refuses(new_dog, "Selftest"))
    add_test_mesh(good, rig)
    problems = check_dog(good)
    step("good dog has no errors", not errors_of(problems), [p["code"] for p in problems])
    step("master and dog rig are mirror-exact (bone ends and rolls)", not symmetry_faults(add_test_mesh(good, rig, "selftest_sym"), rig),
         symmetry_faults(bpy.data.objects["selftest_sym"], rig))
    lopsided = bpy.data.objects["selftest_sym"]
    lopsided.data.vertices[0].co.x += 0.05
    faults = symmetry_faults(lopsided, None)
    step("a vertex 0.05 mm off its mirror is refused, by number", [c for c, _ in faults] == ["ASYM_MESH"] and "0.050 mm off" in faults[0][1], faults)
    lopsided.data.vertices[0].co.x -= 0.05
    lopsided.vertex_groups.new(name="region.ear-own.L").add([0], 1.0, "REPLACE")
    lopsided.vertex_groups.new(name="region.ear-own.R")
    step("a weight on one side only is refused", [c for c, _ in symmetry_faults(lopsided, None)] == ["ASYM_WEIGHTS"])
    with edit_bones(rig) as bones:
        bones["ear.02.L"].roll += 0.2
    step("a rolled bone is refused", any(c == "ASYM_RIG" and "ear.02" in t for c, t in symmetry_faults(lopsided, rig)))
    with edit_bones(rig) as bones:
        bones["ear.02.L"].roll -= 0.2
    bpy.data.objects.remove(lopsided)

    # A broken dog must be caught, must not export, and Sync must repair what it may.
    bad = new_dog("Broken")
    bad_rig = dog_rig(bad)
    with edit_bones(bad_rig) as bones:
        bones.remove(bones["tail.05"])
        bones["jaw"].name = "jaw_x"
        bones["eye.L"].parent = bones["snout"]
    open_box = add_test_mesh(bad, bad_rig, "selftest_open")
    open_box.modifiers.clear()
    open_box.scale = (2, 2, 2)
    bm = bmesh.new()
    bm.from_mesh(open_box.data)
    bmesh.ops.delete(bm, geom=[bm.faces[:][0]], context="FACES")
    bm.to_mesh(open_box.data)
    bm.free()
    codes = {p["code"] for p in check_dog(bad)}
    want = {"BONE_MISSING", "BONE_RENAMED", "BONE_PARENT", "MESH_NO_ARMATURE", "MESH_OPEN", "SCALE_UNAPPLIED"}
    step("broken dog: every fault found", want <= codes, sorted(codes))
    before = {b.name: b.head_local.copy() for b in bad_rig.data.bones}
    added, renamed = sync_from_master(bad)
    step("sync adds only the missing bone", added == ["tail.05"] and renamed == {"jaw": "jaw_x"}, (added, renamed))
    step("sync moved nothing", all((bad_rig.data.bones[n].head_local - h).length < 1e-3 for n, h in before.items()))
    step("synced bone sits where the master has it",
         (bad_rig.data.bones["tail.05"].tail_local - master.data.bones["tail.05"].tail_local).length < 1e-2)

    # A cage: the same box with a live Subdivision before the Armature. Its export must be the
    # smooth surface and still carry the skin, the morph and its own-part region (D-MODEL-1).
    cage = new_dog("Cage")
    box = add_test_mesh(cage, dog_rig(cage), "selftest_cage")
    box.modifiers.new("Subdivision", "SUBSURF").levels = 2
    box.modifiers.move(len(box.modifiers) - 1, 0)
    box.vertex_groups.new(name="region.tail-own").add(range(8), 1.0, "REPLACE")   # all 8: a one-sided tag is an ASYM_WEIGHTS error

    report = export_dogs([good, bad, cage], out)
    by_name = {d["breed"]: d for d in report["dogs"]}
    glb = by_name["Selftest"]["file"]
    step("good dog exported", glb and os.path.getsize(glb) > 0, glb)
    step("export-settings.json and HOW-TO-USE.txt are beside it", glb and all(os.path.getsize(p) > 0 for p in by_name["Selftest"]["notes"])
         and json.load(open(by_name["Selftest"]["notes"][0], encoding="utf-8"))["gltfExporter"]["export_apply"] is False)
    step("broken dog refused", not by_name["Broken"]["ok"] and not by_name["Broken"]["file"] and not report["ok"])

    if glb:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=glb)
        new = set(bpy.data.objects) - before
        got = {b.name for o in new if o.type == "ARMATURE" for b in o.data.bones}
        step("bone names survive GLB", got == set(names), sorted(got ^ set(names)))
        # Trap: the importer also adds an "Icosphere" mesh as its bone display shape.
        meshes = [o for o in new if o.type == "MESH" and o.find_armature()]
        bpy.context.view_layer.update()   # matrix_world of fresh objects is stale until this
        step("skin and morph survive GLB", len(meshes) == 1 and "spine.02" in meshes[0].vertex_groups
             and meshes[0].data.shape_keys and "selftest_morph" in meshes[0].data.shape_keys.key_blocks)
        # glTF is +Y up, nose to +Z; the importer turns that back into Blender Z up, nose to -Y.
        # Trap: the importer reads glTF numbers as metres and scales them into this mm scene (x1000), but the
        # exporter writes Blender units as they are. So the FILE holds mm (glTF Y up): read it, not the import.
        with open(glb, "rb") as f:
            f.seek(12)
            gltf = json.loads(f.read(int.from_bytes(f.read(4), "little") + 4)[4:])
        top = max(a["max"][1] for a in gltf["accessors"] if a.get("type") == "VEC3" and "max" in a)
        step("size and up axis survive GLB (the file is in mm, D-UNITS-1)", abs(top - 575) < 1, top)

    step("cage is untouched by export", len(box.data.vertices) == 8 and box.name in cage.objects
         and [md.type for md in box.modifiers] == ["SUBSURF", "ARMATURE"] and "Cage_rig" in cage.objects and len(cage.all_objects) == 2)
    if by_name["Cage"]["file"]:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=by_name["Cage"]["file"])
        meshes = [o for o in set(bpy.data.objects) - before if o.type == "MESH" and o.find_armature()]
        keys = meshes[0].data.shape_keys.key_blocks if len(meshes) == 1 and meshes[0].data.shape_keys else {}
        lift = max((d.co.z - v.co.z for d, v in zip(keys["selftest_morph"].data, meshes[0].data.vertices)), default=0) if "selftest_morph" in keys else 0
        step("cage exports its subdivided surface with skin, morph and own-part region", len(meshes) == 1 and len(meshes[0].data.vertices) >= 98
             and "spine.02" in meshes[0].vertex_groups and lift > 2 and "_REGION_TAIL_OWN" in meshes[0].data.attributes, (len(meshes), lift))
    else:
        step("cage exported", False, by_name["Cage"]["problems"])


    ok = all(s["ok"] for s in steps)
    return {"k9": "selftest", "ok": ok, "bones": len(names), "out": report["out"], "steps": steps}


# ----------------------------------------------------------------------------------------
# Command line. Blender passes everything after "--" to the script.
# ----------------------------------------------------------------------------------------
def run_cli(argv):
    parser = argparse.ArgumentParser(prog="k9_panel.py")
    parser.add_argument("--check", metavar="BREED")
    parser.add_argument("--export", metavar="BREED")
    parser.add_argument("--export-all", action="store_true")
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--out", help=f"output folder (default: the panel field, else {DEFAULT_OUT})")
    args = parser.parse_args(argv)
    try:
        if args.selftest:
            report = selftest(args.out or tempfile.mkdtemp(prefix="k9_selftest_"))
        elif args.check:
            problems = check_dog(find_dog(args.check))
            report = {"k9": "check", "ok": not errors_of(problems), "breed": args.check, "problems": problems}
        elif args.export or args.export_all:
            colls = dog_collections() if args.export_all else [find_dog(args.export)]
            report = export_dogs(colls, args.out or bpy.context.scene.k9_out_dir, backup=args.export_all)
            if not colls:
                report["error"] = "There are no dog collections in this file."
        else:
            parser.error("nothing to do: use --check, --export, --export-all or --selftest")
    except K9Error as err:
        report = {"k9": "error", "ok": False, "error": str(err)}
    except Exception:   # a crash must still fail the build, not exit 0
        report = {"k9": "error", "ok": False, "error": traceback.format_exc()}
    print(json.dumps(report))
    if args.selftest:
        for s in report.get("steps", []):
            print(f"  {'ok  ' if s['ok'] else 'FAIL'} {s['step']}" + ("" if s["ok"] else f"  -> {s['detail']}"))
        print("K9 SELFTEST:", "PASS" if report["ok"] else "FAIL")
    sys.stdout.flush()
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    register()
    if "--" in sys.argv:   # only true on the command line, never when pasted into the Text Editor
        run_cli(sys.argv[sys.argv.index("--") + 1:])
