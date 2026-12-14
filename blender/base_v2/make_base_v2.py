"""MAKE BASE V2 - builds the v2 base mesh in Blender from cage_v2.py, checks it, and writes what the guard reads.

  B = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python blender/base_v2/make_base_v2.py --
  B [--out S:/ai/k9/.tmp/dogbuild/v2] [--renders]

What it does, in order (one function each):
  1. cage_object: cage_v2.build_cage() as one mesh in a mm scene (D-UNITS-1), X-mirror on, Subdivision 2;
     fit_surface moves the cage so its SUBDIVIDED surface passes through the designed points (a subdivision
     surface shrinks inside its cage; thin legs and toes most).
  2. rig_object: the K9 master rig (k9_panel BONE_TABLE, names and parents untouched), its joints moved to
     the Labrador anatomy, the eye and both lids pivoting at the eyeball's centre (step 0).
  3. add_fit_keys: the 15 fit sliders, 30 keys, on Basis. muzzle-length's .min/.max ARE the short and long
     muzzle shapes (cage_v2.muzzle_shape); the other 14 are the old master's functions (make_placeholder_labrador).
  4. measure: crossings at rest and at every key end (both quad diagonals), symmetry (k9_panel), the
     socket rules on the fitted mesh, piece counts against the budget, the skeleton against BONE_TABLE.
  5. Saves <out>/base_v2.blend (compressed, no .blend1) and blender/base_v2/base_v2.summary.json (the guard's
     input), prints one JSON line. --renders also writes <out>/renders/ for review_sheet.py.
Not in step 1a: weights (1b, by part tag), eyes, mouth, nose pad (1b), parts on the sockets (step 2).
Traps:
  - Keys are written on the cage (Basis). Never author a key on a Multires level: the export bakes the
    evaluated surface per key (k9_panel.baked_surface), so the detail rides on the cage's key, see README.
  - Blender 5 gives a new shape key value 1.0; every key is set back to 0 or the GLB loads with every fit on.
"""
import argparse
import importlib.util
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Vector, kdtree

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cv = load("cage_v2", os.path.join(HERE, "cage_v2.py"))
fr = load("face_rig_v2", os.path.join(HERE, "face_rig_v2.py"))
fv = cv.face_v2
ph = load("make_placeholder_labrador", os.path.join(ROOT, "blender", "placeholder", "make_placeholder_labrador.py"))   # old fits, self_hits
k9 = ph.k9
anatomy = cv.anatomy

NAME = "BaseV2"
SUMMARY = os.path.join(HERE, "base_v2.summary.json")
SUBDIV = 2
FIT_REACH = 0.33
# The fit sliders: the old master's 15, plus flews (step 1b: flat over the lip at .min, hanging flews and jowls at .max).
FIT = {**ph.FIT, "flews": ("fit.flews.min", "fit.flews.max")}       # fit_surface: how far a cage vertex may move, as a share of its shortest edge
MM = cv.MM


def coords(mesh, attr="co"):
    out = np.empty(len(mesh.vertices) * 3, dtype=np.float64)
    mesh.vertices.foreach_get(attr, out)
    return out.reshape(-1, 3)


def evaluated(obj):
    return obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data


def start_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    units = bpy.context.scene.unit_settings
    units.system, units.scale_length, units.length_unit = "METRIC", k9.UNIT_SCALE, "MILLIMETERS"


def cage_object(coll, cage):
    mesh = bpy.data.meshes.new(NAME + "_body")
    mesh.from_pydata(cage["co"].tolist(), [], cage["faces"].tolist())
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.use_mirror_x = True
    piece = mesh.attributes.new("k9_piece", "INT", "FACE")
    piece.data.foreach_set("value", cage["piece"].tolist())
    slot = mesh.attributes.new("k9_socket_slot", "INT", "POINT")
    slot.data.foreach_set("value", [cage["slot"].get(i, 0) for i in range(len(mesh.vertices))])
    body = bpy.data.objects.new(NAME + "_body", mesh)
    coll.objects.link(body)
    for name, group in cage["groups"].items():
        vg = body.vertex_groups.new(name=name)
        for v, w in group.items():
            vg.add([int(v)], float(w), "REPLACE")
    sub = body.modifiers.new("Subdivision", "SUBSURF")
    sub.levels = sub.render_levels = SUBDIV
    fit_surface(body)
    co = coords(mesh)
    co[:, 2] = np.maximum(co[:, 2], 0)
    mesh.vertices.foreach_set("co", co.ravel())
    mesh.update()
    return body


def add_coat(body):
    """The coat the app reads, as every shipped breed has it: a `Col` colour attribute (linear coat colour, dark on
    the eyeballs and nose pad) and one matte material whose Base Color is that attribute, so the glTF export writes
    COLOR_0 and a non-metallic material. Why both: with no material the export falls back to glTF's default (full
    metal: the dog renders dark); a material with no COLOR_0 (scratch export 5de45e56, 2026-12-15) was invisible
    in the app until the first brush stroke. The app reads the median colour as the coat and anything darker as a
    fixed feature (src/engine/colour/mixCoatColour.ts), so the eyes and nose keep their darkness on any coat."""
    linear = lambda h: np.array([((int(h[i:i + 2], 16) / 255 + 0.055) / 1.055) ** 2.4 for i in (1, 3, 5)])
    rgb = np.tile(linear(ph.COAT), (len(body.data.vertices), 1))
    for name in ("eyeball.L", "eyeball.R", "nose"):
        for v, w in fr.group(body, name).items():
            rgb[v] += (linear(ph.DARK) - rgb[v]) * w
    attr = body.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    attr.data.foreach_set("color", np.hstack([rgb, np.ones((len(rgb), 1))]).astype(np.float32).ravel())
    mat = bpy.data.materials.new("K9_base_v2_coat")
    shader = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Roughness"].default_value = 0.72
    shader.inputs["Metallic"].default_value = 0.0
    colour = mat.node_tree.nodes.new("ShaderNodeVertexColor")
    colour.layer_name = "Col"
    mat.node_tree.links.new(colour.outputs["Color"], shader.inputs["Base Color"])
    body.data.materials.append(mat)


def add_regions(body, cage):
    """The region.* groups the K9 panel exports as _REGION_* attributes (k9_panel.baked_surface), for the app:
    - region.ear-own.L/.R, region.tail-own: each socket's patch, its ring included, at 1: what a part replaces
      on a socket base (DECISIONS D-PARTS-3; the app cuts the patch and seats the part on its rim);
    - region.mark.blaze: the white strip up the top of the muzzle for pattern-blaze, the old master's rule
      (placeholder/make_labrador_cage.add_marks) in mm, on head and face skin only.
    Trap: the patch is tagged exactly 1. The subdivision spreads the tag onto the faces round it (0.75, 0.5 ...),
    and the app keeps only what is still 1 (SOCKET_TAG in src/engine/limits.ts)."""
    faces = cage["faces"]
    for socket, name in (("ear.L", "region.ear-own.L"), ("ear.R", "region.ear-own.R"), ("tail", "region.tail-own")):
        body.vertex_groups.new(name=name).add(sorted({int(x) for f in cage["capFaces"][socket] for x in faces[f]}), 1.0, "REPLACE")
    mesh = body.data
    co = coords(mesh)
    normal = np.empty(len(co) * 3)
    mesh.vertex_normals.foreach_get("vector", normal)
    normal = normal.reshape(-1, 3)
    on_head = np.zeros(len(co), bool)
    for f, piece in zip(faces, cage["piece"]):
        if cv.PIECES[piece] in ("head", "face"):
            on_head[list(f)] = True
    # Not the eyes, the mouth's inside, the tongue or the nostrils: they face up in places but are not coat.
    for name, group in cage["groups"].items():
        if name.startswith(("eye", "lid", "mouth", "tongue", "nostril")):
            on_head[[int(v) for v in group]] = False
    eye_y = cage["eyes"]["L"][0][1]
    blaze = on_head * cv.ramp(np.abs(co[:, 0]), 26.0, 12.0) * cv.ramp(normal[:, 2], 0.0, 0.4) * cv.ramp(co[:, 1], eye_y + 90.0, eye_y + 50.0)
    group = body.vertex_groups.new(name="region.mark.blaze")
    for i in np.nonzero(blaze > 0.01)[0]:
        group.add([int(i)], float(blaze[i]), "REPLACE")


def bare_part_chains(body, rig):
    """The ear and tail chains hold no skin on the base: bone heat gives ear.* and tail.* a share of the skull and
    rump round the sockets, which is handed to the chain's parent (head, pelvis). A part brings its own chain skin;
    the app tells a socket base by its chains holding none (DECISIONS D-PARTS-3), and otherwise cuts that share
    out of the head as if it were the breed's own ear. The groups stay, empty: the export's bones come from the rig."""
    for bone in rig.data.bones:
        if not bone.name.startswith(("ear.", "tail.")) or bone.name not in body.vertex_groups:
            continue
        up = bone.parent
        while up.name.startswith(("ear.", "tail.")):
            up = up.parent
        src = body.vertex_groups[bone.name]
        dst = body.vertex_groups.get(up.name) or body.vertex_groups.new(name=up.name)
        for v in body.data.vertices:
            moved = sum(g.weight for g in v.groups if g.group == src.index)
            if moved > 0:
                dst.add([v.index], moved + sum(g.weight for g in v.groups if g.group == dst.index), "REPLACE")
        src.remove(range(len(body.data.vertices)))


def fit_surface(body, rounds=4, target=None):
    """Move the cage so the subdivided surface passes through where the cage was put (ported from the old
    master). Trap: unbounded, this folds the cage where rings sit close; no vertex leaves its place by more
    than FIT_REACH of its shortest edge. With `target` (designed points, before any key is on), returns the
    cage fitted to them and leaves the mesh as it was: a shape key's own fit (see add_fit_keys)."""
    mesh = body.data
    n = len(mesh.vertices)
    keep = coords(mesh).copy() if target is not None else None
    target = coords(mesh).copy() if target is None else np.asarray(target, float)
    co = target.copy()
    edges = np.array([e.vertices[:] for e in mesh.edges])
    length = np.linalg.norm(target[edges[:, 0]] - target[edges[:, 1]], axis=1)
    shortest = np.full(n, np.inf)
    for side in (0, 1):
        np.minimum.at(shortest, edges[:, side], length)
    for _ in range(rounds):
        mesh.vertices.foreach_set("co", co.ravel())
        mesh.update()
        limit = coords(evaluated(body))[:n]                  # the cage's own vertices come first
        move = co + 0.7 * (target - limit) - target
        far = np.linalg.norm(move, axis=1)
        co = target + move * np.minimum(1, FIT_REACH * shortest / np.maximum(far, 1e-9))[:, None]
    co = 0.5 * (co + mirror_of(co, target))                  # exact symmetry, whatever rounding the fit had
    mesh.vertices.foreach_set("co", (co if keep is None else keep).ravel())
    mesh.update()
    return co


def mirror_of(co, reference):
    """co's mirror image re-indexed so row i is the mirror of row i's partner (pairs found on `reference`)."""
    kd = kdtree.KDTree(len(reference))
    for i, p in enumerate(reference):
        kd.insert(p, i)
    kd.balance()
    pair = np.array([kd.find((-p[0], p[1], p[2]))[1] for p in reference])
    return co[pair] * [-1, 1, 1]


def fit_rig(rig, cage):
    """Move the dog's copy of the master rig to the anatomy. Names, parents and count stay the table's.
    The eye looks along its gaze from the eyeball's centre; both lids pivot there and turn about the eye's
    corner axis (their roll puts bone X on it), so a blink keeps the corners still. The tongue lies on the
    cavity floor (face_v2.TONGUE)."""
    joints = {n: (np.array(h) * MM, np.array(t) * MM) for n, (h, t) in anatomy.JOINTS.items()}
    c, n, a, b = (np.array(v) for v in cage["eyes"]["L"])
    ahead, beta = fv.lid_pivot()
    pivot, tilt = c + n * ahead, np.radians(beta)
    joints["eye.L"] = (c, c + n * 25)
    joints["eyelid.upper.L"] = (pivot, pivot + (n * np.cos(tilt) + b * np.sin(tilt)) * 25)   # along its margin plane
    joints["eyelid.lower.L"] = (pivot, pivot + (n * np.cos(tilt) - b * np.sin(tilt)) * 25)
    lip = lambda y: float(anatomy.lip_z(y / MM)) * MM
    floor = [np.array((0, y, lip(y) - fv.TONGUE_DROP)) for y, _, _ in fv.TONGUE]
    for k in range(4):
        joints[f"tongue.0{k + 1}"] = (floor[k], floor[k + 1])
    roll = {lid: np.cross(a, joints[lid][1] - pivot) for lid in ("eyelid.upper.L", "eyelid.lower.L")}
    with k9.edit_bones(rig) as bones:
        for name, _, _, _ in k9.expand_bone_table():
            left = name[:-2] + ".L" if name.endswith(".R") else name
            flip = np.array((-1, 1, 1)) if name.endswith(".R") else np.ones(3)
            bone = bones[name]
            bone.head, bone.tail = (Vector(p * flip) for p in joints[left])
            if left in roll:   # Z = a x Y, so X = a; the right side's Z is the mirror (k9_panel symmetry_faults)
                bone.align_roll(Vector(roll[left] * flip))
            else:
                bone.align_roll(Vector((0, -1, 0)) if abs(bone.y_axis.z) > 0.9 else Vector((0, 0, 1)))   # the panel's roll rule
    return rig


def ear_weight(co, cage):
    """0..1 per vertex: the ear socket patches, eased out over 35 mm round them (ear-set moves these)."""
    w = np.zeros(len(co))
    for name in ("ear.L", "ear.R"):
        ring = co[cage["sockets"][name]]
        dist = np.linalg.norm(co - ring.mean(axis=0), axis=1)
        w = np.maximum(w, cv.ramp(dist, 35.0, 12.0))
    return w


def add_fit_keys(body, rig, cage):
    """Every fit key (value 0) and {key: {bone: joint offset mm}}. The old fits are written in metres
    against the Labrador; they are called on co / MM and scaled back."""
    mesh = body.data
    co, normal = coords(mesh), coords(mesh, "normal")
    edges = np.array([e.vertices[:] for e in mesh.edges])
    length = np.linalg.norm(co[edges[:, 0]] - co[edges[:, 1]], axis=1)
    room = np.full(len(co), np.inf)
    for end in (0, 1):
        np.minimum.at(room, edges[:, end], length)
    # build: skin along its normal; the head keeps its size, the legs take a third (ph.add_fit_morphs' share by position)
    share = (0.35 + 0.65 * cv.ramp(co[:, 2], 230, 300)) * cv.ramp(ph.neck_station(co / MM), 1.05, 0.8)
    thicken = lambda mm: co + normal * (np.sign(mm) * np.minimum(abs(mm) * share, 0.2 * room))[:, None]
    roll = np.zeros(len(co))
    for v in cage["groups"]["loops.nose-roll"]:
        roll[v] = 1.0
    ears = ear_weight(co, cage)
    # The short muzzle key is fitted on its own, from the DESIGNED points: the basis cage's fit offsets,
    # squeezed with it to a third of their spacing, would stand out as ridges round a short muzzle.
    # The long key stays the basis cage moved (fitted on its own it crossed itself at the nose: 84 pairs).
    carry = np.arange(len(co))
    carry[list(cage["carry"])] = list(cage["carry"].values())
    muzzle = {-1.0: fit_surface(body, target=cv.muzzle_shape(cage["co"], -1.0, roll, carry)), 1.0: cv.muzzle_shape(co, 1.0, roll)}
    names = [b.name for b in rig.data.bones]
    heads = np.array([rig.data.bones[n].head_local for n in names])
    ear_bones = np.array([n.startswith("ear.") for n in names], float)
    metres = lambda fn: (lambda p, k: fn(p / MM, k) * MM)
    rules = {"build": (lambda p, k: thicken(k) if p is co else p, -8.0, 14.0),
             "ear-set": (lambda p, k: p + np.outer(ears if p is co else ear_bones, (0, 0, k)), -ph.EAR_SET_M * MM, ph.EAR_SET_M * MM),
             "muzzle-length": (lambda p, k: muzzle[k] if p is co else cv.muzzle_shape(p, k), -1.0, 1.0)}
    for control, (fn, lo, hi) in ph.FIT_MORPHS.items():
        rules.setdefault(control, (metres(fn), lo, hi))
    lip = lambda y: float(anatomy.lip_z(y / MM)) * MM
    rules["flews"] = (lambda p, k: fv.flews_key(p, cage["groups"], k, lip) if p is co else p, -1.0, 1.0)
    body.shape_key_add(name="Basis")
    offsets = {}
    for control, names_ in FIT.items():
        fn, lo, hi = rules[control]
        for name, k in zip(names_, (lo, hi)):
            key = body.shape_key_add(name=name)
            key.data.foreach_set("co", fn(co, k).astype(np.float32).ravel())
            key.value = 0.0
            moved = fn(heads, k) - heads
            offsets[name] = {n: [round(float(x), 3) for x in d] for n, d in zip(names, moved) if np.abs(d).max() > 1e-6}
    return offsets


def add_expression_keys(body, cage):
    """expr.<name> for face_v2.EXPRESSIONS: authored once on the shared head, head-only (spec: sparse in the GLB).
    Returns the names of keys that move anything outside the head (must be none)."""
    co = coords(body.data)
    piece = np.array([cv.PIECES[p] for p in cage["piece"]])
    head = np.zeros(len(co), bool)
    for f, p in zip(cage["faces"], piece):
        if p in ("head", "face"):
            head[f] = True
    for f, p in zip(cage["faces"], piece):          # a vertex shared with the neck or an eyeball stays put
        if p not in ("head", "face"):
            head[f] = False
    corner = co[max((v for v in cage["groups"]["mouth.upper"] if co[v, 0] > 0), key=lambda v: co[v, 1])]
    keys = fv.expression_keys(co, cage["groups"], cage["eyes"]["L"], corner, head)
    outside = []
    for name, pts in keys.items():
        key = body.shape_key_add(name="expr." + name)
        key.data.foreach_set("co", pts.astype(np.float32).ravel())
        key.value = 0.0
        if np.abs(pts - co)[~head].max(initial=0) > 1e-6:
            outside.append(name)
    return outside


def socket_report(body, cage):
    """The socket rings on the fitted mesh, and their caps' outward normals (from the cap faces)."""
    co = coords(body.data)
    faces = [p.vertices[:] for p in body.data.polygons]
    rings = {n: co[r] for n, r in cage["sockets"].items()}
    outward = {n: sum(cv.newell(co[list(faces[f])]) for f in fs) for n, fs in cage["capFaces"].items()}
    return rings, outward


def crossings(body):
    """Pairs of crossing triangles on the subdivided surface, at rest and at each key's end; a shell against
    anything else is an allowed overlap (face_rig_v2.crossings)."""
    out = {"rest": fr.crossings(evaluated(body), cv.PIECES)}
    for key in body.data.shape_keys.key_blocks[1:]:
        key.value = 1.0
        out[key.name] = fr.crossings(evaluated(body), cv.PIECES)
        key.value = 0.0
    return out


def face_gates(body, rig, slots):
    """The face's gates (plan "Gates"): blink, eye turn, mouth open with the tongue out at rest, short and long
    muzzle and full flews. The lids turn rigidly to meet (face_v2 Traps)."""
    fr.JAW_OPEN_DEG *= fr.jaw_sign(rig, body)
    for clear in fr.BLINK_CLEAR_MM:            # the smallest clearance at which the closed lids do not cross
        spread = fr.set_blink(rig, body, fr.BLINK_BELOW, clear)
        fr.pose(rig, {**fr.blink_turns("L"), **fr.blink_turns("R")})
        blink_hits = fr.crossings(evaluated(body), cv.PIECES)
        fr.pose(rig, {})
        if not blink_hits:
            break
    gap = fr.blink_gap(body, rig, slots)
    states = [None, "fit.muzzle-length.min", "fit.muzzle-length.max", "fit.flews.max"]
    mouth, closed, tongue = fr.mouth_open_gate(body, rig, cv.PIECES, states)
    return {"blinkGapMm": round(gap, 3), "blinkCrossings": blink_hits, 
            "eyeTurnHits": fr.eye_turn_hits(body, rig, cv.PIECES), "mouthOpenCrossings": mouth, "mouthOpenClosed": closed,
            "tongueOutsideSkin": tongue,
            "jawOpenDeg": fr.JAW_OPEN_DEG, "blinkDeg": [round(d, 2) for d in fr.BLINK_DEG], "lidMarginSpreadDeg": round(spread, 2)}


def skeleton_rows(rig):
    return [[b.name, b.parent.name if b.parent else None, [round(x, 3) for x in b.head_local], [round(x, 3) for x in b.tail_local]]
            for b in rig.data.bones]


def build(out):
    start_scene()
    k9.create_master()
    coll = k9.new_dog(NAME)           # the dog collection with its own copy of the master rig
    rig = k9.dog_rig(coll)
    cage = cv.build_cage()
    body = cage_object(coll, cage)
    add_regions(body, cage)
    add_coat(body)
    fit_rig(rig, cage)
    lip = lambda y: float(anatomy.lip_z(y / MM)) * MM
    offsets = add_fit_keys(body, rig, cage)
    outside = add_expression_keys(body, cage)
    fr.skin(body, rig, cv.PIECES, lip, rig.data.bones["jaw"].head_local.y)     # parents the body, adds the Armature
    bare_part_chains(body, rig)
    if [m.type for m in body.modifiers] != ["SUBSURF", "ARMATURE"]:
        raise RuntimeError(f"modifier order {[m.type for m in body.modifiers]}: the Armature must come after the Subdivision")
    face = face_gates(body, rig, cage["lidSlots"])
    rings, outward = socket_report(body, cage)
    counts = cv.piece_counts(cage["piece"])
    crossed = crossings(body)
    summary = {
        "_": "Written by blender/base_v2/make_base_v2.py; read by tests/guards/base-v2.mjs. Do not edit by hand.",
        "step": "1b", "units": "mm", "blender": bpy.app.version_string,
        "vertices": len(body.data.vertices), "quads": sum(len(p.vertices) == 4 for p in body.data.polygons),
        "otherFaces": sum(len(p.vertices) != 4 for p in body.data.polygons),
        "pieces": counts,
        "sockets": {n: {"ring": np.round(r, 3).tolist(), "outward": np.round(outward[n] / np.linalg.norm(outward[n]), 4).tolist()}
                    for n, r in rings.items()},
        "bones": skeleton_rows(rig),
        "shapeKeys": [k.name for k in body.data.shape_keys.key_blocks[1:]],
        "jointOffsetsMm": offsets,
        "checks": {
            "sockets": cv.socket_problems(rings, outward),
            "budget": cv.budget_problems(counts),
            "symmetry": [text for _, text in k9.symmetry_faults(body, rig)],
            "crossings": {k: v for k, v in crossed.items() if v} or {"all": 0},
            "crossingsChecked": len(crossed),
            "closed": is_closed(body.data),
            "expressionKeysOutsideHead": outside,
            **face,
        },
        "headLengthMm": round(float(coords(body.data)[:, 1].min() - rig.data.bones["head"].head_local.y) * -1, 1),
        "sizeMm": np.round(coords(evaluated(body)).max(axis=0) - coords(evaluated(body)).min(axis=0), 1).tolist(),
    }
    with open(SUMMARY, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=1)
    os.makedirs(out, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "base_v2.blend"), compress=True)
    return body, rig, summary


def is_closed(mesh):
    """Every edge between exactly two faces (watertight, D-LABEL-1)."""
    uses = {}
    for p in mesh.polygons:
        for e in p.edge_keys:
            uses[e] = uses.get(e, 0) + 1
    return all(n == 2 for n in uses.values()) and len(uses) == len(mesh.edges)


# ----------------------------------------------------------------------------------------
# Renders for the owner's sheet: each view as the cage (flat, with its wires) and as the subdivided surface.
# ----------------------------------------------------------------------------------------
VIEWS = {   # name: (camera position, look-at point) mm; orthographic
    "front": ((0, -3000, 420), (0, 0, 380)),
    "front34": ((2000, -2400, 1000), (0, -60, 360)),
    "side": ((3000, 0, 420), (0, 0, 380)),
    "top": ((0, 0, 3000), (0, 0, 300)),
    "rear": ((0, 3000, 420), (0, 0, 380)),
    "head34": ((1300, -1500, 950), (0, -450, 640)),
}
STATES = {"rest": None, "short": "fit.muzzle-length.min", "long": "fit.muzzle-length.max"}


def render_all(body, folder):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "OBJECT"
    scene.render.resolution_x = scene.render.resolution_y = 900
    scene.render.film_transparent = False
    scene.world = scene.world or bpy.data.worlds.new("World")
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = "ORTHO"
    cam.data.clip_end = 20000
    body.color = (0.80, 0.78, 0.74, 1)
    flat = bpy.data.objects.new("cage_flat", body.data.copy())
    wire = bpy.data.objects.new("cage_wire", body.data.copy())
    for obj, rgb in ((flat, (.85, .85, .83, 1)), (wire, (.05, .05, .05, 1))):
        scene.collection.objects.link(obj)
        obj.color = rgb
    flat.data.polygons.foreach_set("use_smooth", [False] * len(flat.data.polygons))
    lines = wire.modifiers.new("Wireframe", "WIREFRAME")
    lines.thickness, lines.use_replace = 1.6, True
    rig = body.parent
    rig.hide_render = True
    os.makedirs(folder, exist_ok=True)
    for state, key in STATES.items():
        for obj in (body, flat, wire):
            for kb in obj.data.shape_keys.key_blocks[1:]:
                kb.value = 1.0 if kb.name == key else 0.0
        for view, (at, look) in VIEWS.items():
            cam.location = at
            direction = Vector(look) - Vector(at)
            # Trap: a camera's up is its own Y; looking straight down, turn it so the nose points left.
            cam.rotation_euler = (0, 0, -1.5708) if view == "top" else direction.to_track_quat("-Z", "Y").to_euler()
            cam.data.ortho_scale = 360 if view == "head34" else 1050
            for kind, shown in (("cage", (flat, wire)), ("smooth", (body,))):
                for obj in (body, flat, wire):
                    obj.hide_render = obj not in shown
                scene.render.filepath = os.path.join(folder, f"{state}_{view}_{kind}.png")
                bpy.ops.render.render(write_still=True)


FACE_VIEWS = {"headside": ((900, -470, 640), (0, -470, 630), 240), "head34o": ((900, -1000, 760), (0, -480, 630), 240),
              "eye": ((700, -900, 800), (40, -452, 680), 70)}
# (shape key or None, pose, views): the face gates' states, shown (coordinator: open mouth short and long,
# side and 3/4; the blink close up).
FACE_STATES = {"open-rest": (None, "open", ("headside", "head34o")), "open-short": ("fit.muzzle-length.min", "open", ("headside", "head34o")),
               "open-long": ("fit.muzzle-length.max", "open", ("headside", "head34o")), "open-flews": ("fit.flews.max", "open", ("headside", "head34o")),
               "blink": (None, "blink", ("eye",)), "eyeopen": (None, None, ("eye",))}


def render_face(body, folder):
    """The smooth dog posed for the face gates (run after render_all: same camera and engine)."""
    scene, cam, rig = bpy.context.scene, bpy.context.scene.camera, body.parent
    for obj in scene.objects:
        if obj.type == "MESH":
            obj.hide_render = obj is not body
    for state, (key, posed, views) in FACE_STATES.items():
        turns = {"open": fr.mouth_open_turns(), "blink": {**fr.blink_turns("L"), **fr.blink_turns("R")}}.get(posed, {})
        rest = fr.set_state(body, rig, key, turns)       # joints fitted to the key, as the app poses a fitted dog
        for view in views:
            at, look, scale = FACE_VIEWS[view]
            cam.location = at
            cam.rotation_euler = (Vector(look) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
            cam.data.ortho_scale = scale
            scene.render.filepath = os.path.join(folder, f"{state}_{view}_smooth.png")
            bpy.ops.render.render(write_still=True)
        fr.reset_state(body, rig, rest)


BLINK_GAP_MM = 0.1   # plan "Gates": the closed lids' margins within this after subdivision


def face_problems(checks):
    """The face gates that fail, as lines for the summary and the sheet."""
    out = []
    if checks["blinkGapMm"] > BLINK_GAP_MM:
        out.append(f"blink gap {checks['blinkGapMm']} mm > {BLINK_GAP_MM}")
    for name in ("blinkCrossings", "eyeTurnHits"):
        if checks[name]:
            out.append(f"{name} {checks[name]}")
    out += [f"mouth open at {k}: {v} crossings" for k, v in checks["mouthOpenCrossings"].items() if v]
    out += [f"mouth open at {k}: {v} tongue vertices outside the skin" for k, v in checks["tongueOutsideSkin"].items() if v]
    if not checks["mouthOpenClosed"]:
        out.append("mouth open: a shell is not closed")
    out += [f"expression {n} moves outside the head" for n in checks["expressionKeysOutsideHead"]]
    return out


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=os.path.join(ROOT, ".tmp", "dogbuild", "v2"))
    parser.add_argument("--renders", action="store_true")
    args = parser.parse_args(argv)
    body, rig, summary = build(args.out)
    if args.renders:
        render_all(body, os.path.join(args.out, "renders"))
        render_face(body, os.path.join(args.out, "renders"))
    checks = summary["checks"]
    ok = not (checks["sockets"] or checks["budget"] or checks["symmetry"]) and checks["crossings"] == {"all": 0} and checks["closed"] \
        and not face_problems(checks)
    print(json.dumps({"k9": "base-v2", "ok": ok, "quads": summary["quads"], "pieces": summary["pieces"], "checks": checks,
                      "sizeMm": summary["sizeMm"]}))
    sys.exit(0 if ok else 1)


main()
