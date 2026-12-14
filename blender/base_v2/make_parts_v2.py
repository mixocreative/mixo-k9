"""MAKE PARTS V2 - step 2: every ear and tail part merged on the fitted v2 base, checked, rendered. Blender 5.2.

  "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup \
      --python blender/base_v2/make_parts_v2.py -- [--renders] [--only ear-rose,tail-bob]

Reads `.tmp/dogbuild/v2/base_v2.blend` (make_base_v2.py's product; run that first). For each catalogue part
(`blender/parts/part_shapes.py`), `parts_v2.build_part` cuts it on the socket ring; this script merges it into a
copy of the fitted base (both ears for an ear part, the socket's patch removed), skins it (the base's weights,
the part along its chain), and measures:
  - socket: the part's first ring is the socket ring, slot for slot (the merge is by index, so this is exact);
  - all quads, closed, exactly symmetric, within its budget row (spec.json: ear-parts is both ears);
  - crossings inside the part at rest and in its poses (ears turned back and forward, the tail up and
    wagging), on the subdivided dog; crossings between the part and the body are the allowed overlap (an ear
    lying on the cheek, a curl on the back, D-EAR-1) and are reported, not failed.
Writes blender/base_v2/parts_v2.summary.json and, with --renders, .tmp/dogbuild/v2/parts/<id>_<view>.png for
review_sheet.py --step 2. Saves .tmp/dogbuild/v2/parts_v2.blend (one collection per part; a build product).
Trap: the parts here follow the base's REST shape only. On a fitted breed the app moves the root ring with
the body (D-PARTS-3, step 3); a part never carries the body's fit keys.
"""
import argparse
import importlib.util
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Vector, kdtree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.dont_write_bytecode = True


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cv = load("cage_v2", os.path.join(HERE, "cage_v2.py"))
pv = load("parts_v2", os.path.join(HERE, "parts_v2.py"))
fr = load("face_rig_v2", os.path.join(HERE, "face_rig_v2.py"))
BASE = os.path.join(ROOT, ".tmp", "dogbuild", "v2", "base_v2.blend")
SUMMARY = os.path.join(HERE, "parts_v2.summary.json")
SPEC = json.load(open(os.path.join(HERE, "spec.json"), encoding="utf-8"))
CHAINS = {"ear": ["ear.01", "ear.02", "ear.03"], "tail": ["tail.01", "tail.02", "tail.03", "tail.04", "tail.05"]}
ROOT_BONE = {"ear": "head", "tail": "pelvis"}
# Over this share of the part the root bone hands over to the chain. 0.15 on the saber tail folded its
# first band at a 35 deg wag (1 crossing); the tail eases over longer. An ear eases over 0.6: at 0.15 a
# hanging flap nearer the cheek folded its root band in the "forward" pose (the pendant: 340 crossings).
ROOT_EASE = {"ear": 0.6, "tail": 0.3}
# The part's poses for the crossing check: (axis, degrees). An ear turns at its first bone only; a tail spreads
# the turn evenly over its five bones. An ear bone's roll puts its Z forward (k9_panel's roll rule), so a turn
# about Z swings the ear OUT from the head (+) or INTO it (-), and a turn about X swings it forward / back.
# Trap (quality round 2): the old "forward" pose was Z -25, a swing 25 deg INTO the skull (rendered, 2026-12-15),
# so a flap lying on the cheek could only pass it by standing 22-28 mm off: the headphones. An ear cannot
# swing into its own head; the poses are now out, forward and back.
POSES = {"ear": {"out": ("Z", 25.0), "forward": ("X", 25.0), "back": ("X", -25.0)},
         "tail": {"up": ("X", -40.0), "wag": ("Z", 35.0), "down": ("X", 30.0)}}
VIEWS = {"ear": {"front": ((0, -1500, 700), (0, -380, 680), 300), "34": ((1100, -1300, 900), (0, -380, 660), 300),
                 "side": ((1500, -380, 690), (0, -380, 680), 300)},
         "tail": {"34": ((1300, 1500, 900), (0, 380, 460), 520), "side": ((1500, 380, 460), (0, 380, 460), 520),
                  "top": ((0, 380, 2000), (0, 380, 460), 520)}}


def body_parts():
    """The fitted base body and rig from base_v2.blend, and the cage's socket and patch bookkeeping (with
    `skin`, the subdivided body's rest vertices and normals, that parts_v2 lays a hanging flap on)."""
    bpy.ops.wm.open_mainfile(filepath=BASE)
    body, rig = bpy.data.objects["BaseV2_body"], bpy.data.objects["BaseV2_rig"]
    cage = cv.build_cage()
    cage["skin"] = skin_of(body)
    return body, rig, cage


def skin_of(body):
    """(points, normals) of the body's subdivided rest surface, eyeballs and tongue left out (a flap is laid on
    the skin, never on a shell)."""
    mesh = fr.evaluated(body)
    shells = {cv.PIECES.index(p) for p in fr.SHELLS}
    piece = [0] * len(mesh.polygons)
    mesh.attributes["k9_piece"].data.foreach_get("value", piece)
    keep = sorted({v for p, k in zip(mesh.polygons, piece) if k not in shells for v in p.vertices})
    return (np.array([mesh.vertices[i].co for i in keep]), np.array([mesh.vertices[i].normal for i in keep]))


def part_rig(rig, part, kind, coll):
    """A copy of the base rig with the part's chain laid along its path, root to tip in equal lengths (the
    right ear's the mirror). A breed changes bone positions only (plan "Skeleton")."""
    new = rig.copy()
    new.data = rig.data.copy()
    coll.objects.link(new)
    bpy.context.view_layer.objects.active = new
    bpy.ops.object.mode_set(mode="EDIT")
    chain = CHAINS[kind]
    ends = pv.along(part["path"], np.linspace(0, 1, len(chain) + 1))
    for side, flip in ((".L", 1), (".R", -1)) if kind == "ear" else (("", 1),):
        for k, name in enumerate(chain):
            bone = new.data.edit_bones[name + side]
            bone.head, bone.tail = Vector(ends[k] * [flip, 1, 1]), Vector(ends[k + 1] * [flip, 1, 1])
            bone.align_roll(Vector((0, -1, 0)) if abs(bone.y_axis.z) > 0.9 else Vector((0, 0, 1)))   # the panel's roll rule
    bpy.ops.object.mode_set(mode="OBJECT")
    return new


def part_mesh(part_id, body, rig, cage, fit=None, hug=None):
    """A new object: the base with the part merged on (both ears for an ear), skinned and subdivided, on its
    own copy of the rig."""
    spec = pv.part_shapes.PARTS[part_id]
    kind = spec["kind"]
    co = np.array([v.co for v in body.data.vertices])
    faces = [list(p.vertices) for p in body.data.polygons]
    sockets = ["ear.L", "ear.R"] if kind == "ear" else ["tail"]
    left = pv.build_part(part_id, co[cage["sockets"]["ear.L" if kind == "ear" else "tail"]], fit, cage["skin"], hug)
    parts = [("part.L" if kind == "ear" else "part", left, cage["sockets"][sockets[0]])]
    if kind == "ear":
        parts.append(("part.R", pv.mirror_part(left), cage["sockets"]["ear.R"]))
    drop = {f for s in sockets for f in cage["capFaces"][s]}
    new_co, new_faces, piece, kept = pv.joined(co, faces, drop, parts)
    mesh = bpy.data.meshes.new(f"{part_id}_mesh")
    mesh.from_pydata(new_co.tolist(), [], new_faces)
    mesh.update()
    values = [0] * len(body.data.polygons)
    body.data.attributes["k9_piece"].data.foreach_get("value", values)
    body_piece = [v for i, v in enumerate(values) if i not in drop]
    own = cv.PIECES.index("ear-parts" if kind == "ear" else "tail-part")
    attr = mesh.attributes.new("k9_piece", "INT", "FACE")
    attr.data.foreach_set("value", body_piece + [own] * (len(new_faces) - len(body_piece)))
    obj = bpy.data.objects.new(part_id, mesh)
    coll = bpy.data.collections.new(f"Part_{part_id}")
    bpy.context.scene.collection.children.link(coll)
    coll.objects.link(obj)
    skin(obj, body, kept, parts, kind, len(kept))
    own_rig = part_rig(rig, left, kind, coll)
    sub = obj.modifiers.new("Subdivision", "SUBSURF")
    sub.levels = sub.render_levels = 2
    obj.parent = own_rig
    arm = obj.modifiers.new("Armature", "ARMATURE")
    arm.object = own_rig
    return obj, parts, own_rig


def skin(obj, body, kept, parts, kind, body_count):
    """The base's weights on the body's vertices; a part's along its chain by place (t), eased from the root
    bone over the first quarter so the ring and the part's first loops move as one."""
    names = [g.name for g in body.vertex_groups]
    for name in names:
        obj.vertex_groups.new(name=name)
    for v in body.data.vertices:
        if v.index in kept:
            for g in v.groups:
                obj.vertex_groups[g.group].add([kept[v.index]], g.weight, "REPLACE")
    start = body_count
    for name, part, _ in parts:
        side = name[-2:] if name.endswith((".L", ".R")) else ""
        chain = [b + side for b in CHAINS[kind]]
        w = pv.part_shapes.chain_weights(part["t"], len(chain))
        root = np.clip(1 - part["t"] / ROOT_EASE[kind], 0, 1)     # the first ring stays with the head (or pelvis)
        for i in range(len(part["verts"])):
            vid = start + i
            obj.vertex_groups[ROOT_BONE[kind]].add([vid], float(root[i]), "REPLACE")
            for b, wb in zip(chain, w[i]):
                if wb * (1 - root[i]) > 1e-4:
                    obj.vertex_groups[b].add([vid], float(wb * (1 - root[i])), "REPLACE")
        start += len(part["verts"])


def symmetry_off(mesh):
    """Largest distance (mm) from a vertex's mirror to its nearest vertex."""
    co = np.array([v.co for v in mesh.vertices])
    kd = kdtree.KDTree(len(co))
    for i, p in enumerate(co):
        kd.insert(p, i)
    kd.balance()
    return max(kd.find((-p[0], p[1], p[2]))[2] for p in co)


def part_crossings(obj, names):
    """(inside the part, part against body) crossing triangle pairs on the evaluated dog."""
    mesh = fr.evaluated(obj)
    tris, piece = fr.tris_of(mesh, names)
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromPolygons([v.co.copy() for v in mesh.vertices], tris)
    own = {"ear-parts", "tail-part"}
    inside = against = 0
    for a, b in tree.overlap(tree):
        if a < b and not set(tris[a]) & set(tris[b]):
            pa, pb = piece[a] in own, piece[b] in own
            if pa and pb:
                inside += 1
            elif pa or pb:
                against += not (piece[a] in fr.SHELLS or piece[b] in fr.SHELLS)
    return inside, against


def check(part_id, obj, rig, parts):
    kind = pv.part_shapes.PARTS[part_id]["kind"]
    quads = [len(p.vertices) for p in obj.data.polygons]
    own = sum(len(p["quads"]) for _, p, _ in parts)
    row = SPEC["budget"]["rows"]["ear-parts" if kind == "ear" else "tail-part"]
    out = {"quads": own, "budget": row, "allQuads": set(quads) == {4}, "closed": closed(obj.data),
           "symmetryMm": round(symmetry_off(obj.data), 4), "crossings": {}}
    poses = {"rest": {}}
    for pose, (axis, deg) in POSES[kind].items():
        bones = [b + s for b in CHAINS[kind][:1] for s in (".L", ".R")] if kind == "ear" else CHAINS[kind]
        sign = lambda b: -1 if b.endswith(".R") and axis == "Z" else 1     # the right ear turns the mirror way
        poses[pose] = {b: (axis, deg * sign(b) / len(bones) * (2 if kind == "ear" else 1)) for b in bones}
    for pose, turns in poses.items():
        fr.pose(rig, turns)
        inside, against = part_crossings(obj, cv.PIECES)
        out["crossings"][pose] = {"inside": inside, "againstBody": against}
    fr.pose(rig, {})
    if part_id in pv.ASYMMETRIC:
        out["asymmetricBecause"] = pv.ASYMMETRIC[part_id]
    out["fit"] = list(pv.PART_FIT.get(part_id, (0.0, pv.OUT_MM)))
    if part_id in pv.HUG:
        out["hug"] = list(pv.HUG[part_id])
    out["problems"] = problems(out)
    return out


def closed(mesh):
    uses = {}
    for p in mesh.polygons:
        for e in p.edge_keys:
            uses[e] = uses.get(e, 0) + 1
    return all(n == 2 for n in uses.values())


def problems(r):
    out = []
    if r["quads"] > r["budget"]:
        out.append(f"{r['quads']} quads over the row's {r['budget']}")
    if not r["allQuads"]:
        out.append("not all quads")
    if not r["closed"]:
        out.append("not closed")
    if r["symmetryMm"] > 0.01 and not r.get("asymmetricBecause"):
        out.append(f"not symmetric ({r['symmetryMm']} mm)")
    out += [f"{k}: {v['inside']} crossings inside the part" for k, v in r["crossings"].items() if v["inside"]]
    return out


def render(obj, kind, folder, part_id):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.color_type = "OBJECT"
    scene.render.resolution_x = scene.render.resolution_y = 700
    cam = scene.camera or bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    if cam.name not in scene.collection.objects:
        scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type, cam.data.clip_end = "ORTHO", 20000
    for o in scene.objects:
        if o.type == "MESH":
            o.hide_render = o is not obj
    obj.color = (0.80, 0.78, 0.74, 1)
    wire = bpy.data.objects.new(obj.name + "_wire", obj.data.copy())
    scene.collection.objects.link(wire)
    wire.color = (0.05, 0.05, 0.05, 1)
    lines = wire.modifiers.new("Wireframe", "WIREFRAME")
    lines.thickness, lines.use_replace = 1.2, True
    os.makedirs(folder, exist_ok=True)
    for view, (at, look, scale) in VIEWS[kind].items():
        cam.location = at
        cam.rotation_euler = (Vector(look) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
        cam.data.ortho_scale = scale
        for shown, tag in (((obj,), "smooth"), ((obj, wire), "cage")):
            obj.modifiers["Subdivision"].show_render = tag == "smooth"
            wire.hide_render = wire not in shown
            scene.render.filepath = os.path.join(folder, f"{part_id}_{view}_{tag}.png")
            bpy.ops.render.render(write_still=True)
    obj.modifiers["Subdivision"].show_render = True
    bpy.data.objects.remove(wire)
    obj.hide_render = True


def tune(wanted, body, rig, cage):
    """Print, per part, the starts with the fewest crossings inside the part over rest and its poses, nearest
    the skin first: (lift, out) and, for an ear HUG names, (first key hugged, gap). The chosen values are typed
    into parts_v2.PART_FIT / HUG by hand (a person reads the table and the renders first)."""
    for part_id in wanted:
        rows = []
        ear = pv.part_shapes.PARTS[part_id]["kind"] == "ear"
        lifts = (-15.0, 0.0, 20.0, 40.0, 60.0) if ear else (0.0,)   # a tail's lift would be sideways: off the midline
        outs = (6.0, 10.0, 14.0, 18.0, 22.0, 28.0) if ear else (0.0, 3.0, 6.0, 9.0, 12.0, 20.0)
        hugs = [(k, g) for k in (2, 3, 4) for g in (-3.0, -1.0, 1.0)] if part_id in pv.HUG else [None]
        for lift, out, hug in [(l, o, h) for l in lifts for o in outs for h in hugs]:
            obj, parts, own_rig = part_mesh(part_id, body, rig, cage, (lift, out), hug)
            r = check(part_id, obj, own_rig, parts)
            rows.append((sum(v["inside"] for v in r["crossings"].values()), out, abs(lift), lift, hug,
                         {k: v["inside"] for k, v in r["crossings"].items()}))
            coll = obj.users_collection[0]
            for o in list(coll.objects):
                bpy.data.objects.remove(o)
            bpy.data.collections.remove(coll)
        rows.sort(key=lambda x: x[:3])
        print("TUNE", part_id, rows[:6])


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--renders", action="store_true")
    parser.add_argument("--only", default="")
    parser.add_argument("--tune", action="store_true")
    args = parser.parse_args(argv)
    body, rig, cage = body_parts()
    body.hide_render = True
    wanted = [p for p in pv.part_shapes.PARTS if not args.only or p in args.only.split(",")]
    report = {}
    if args.tune:
        tune(wanted, body, rig, cage)
        return
    for part_id in wanted:
        obj, parts, own_rig = part_mesh(part_id, body, rig, cage)
        report[part_id] = check(part_id, obj, own_rig, parts)
        if args.renders:
            render(obj, pv.part_shapes.PARTS[part_id]["kind"], os.path.join(ROOT, ".tmp", "dogbuild", "v2", "parts"), part_id)
    ok = not any(r["problems"] for r in report.values())
    json.dump({"_": "Generated by make_parts_v2.py (step 2); never edit.", "ok": ok, "parts": report},
              open(SUMMARY, "w", encoding="utf-8"), indent=1)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, ".tmp", "dogbuild", "v2", "parts_v2.blend"), compress=True)
    print(json.dumps({"k9": "parts-v2", "ok": ok, "parts": {k: v["problems"] or "pass" for k, v in report.items()}}))
    sys.exit(0 if ok else 1)


main()
