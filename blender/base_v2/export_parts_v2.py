"""EXPORT PARTS V2 - the ten base v2 parts as catalogue items in a TEST catalogue root. Blender 5.2, headless.

  "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup \
      --python blender/base_v2/export_parts_v2.py [-- --out .tmp/dogbuild/v2/catalogue]

Reads `.tmp/dogbuild/v2/parts_v2.blend` (make_parts_v2.py) and the live base-v2 package in
`.tmp/dogbuild/v2/breeds` (the socket rims and joints the app reads). Writes <out>: a copy of catalogue/ whose
ears/ and tails/ are the v2 parts, <id>/1.glb + 1.json + 1.png (the make_parts_v2 render), and its index.json.
The app reads it with K9_CATALOGUE_ROOT (vite.config.ts); nothing here writes catalogue/.

What a v2 part file is (D-PARTS-3): the LEFT ear or the tail, cut off its merged base at the socket ring, so it
has ONE open root ring (12 or 8 on the cage, 48 or 32 once subdivided: the count of the body's rim in the
packaged detail.glb), subdivided, skinned to its chain only.
Traps:
  - fitPart moves the part's root joint onto the socket's anchor and scales it by chain length (breed / part).
    So the root joint is put ON that anchor (seat_v2.root_anchor) and the joints drawn toward it until the
    chain is the base's length: on base v2 the part lands unmoved and unscaled. That moves the bends by up to
    `pivotShiftMm` (reported); the weights stay the part's own. The real cut is a seat rule in fitPart that
    does not scale or move a part authored in the base's space (D-PARTS-3, not built).
  - The part's first loops hand over to `head` / `pelvis` in make_parts_v2 (ROOT_EASE). A catalogue part
    carries its chain only, so that share goes to the chain's first bone; at rest nothing moves, and the root
    ring itself takes the body's posed ring in the app (seatRing).
  - The ring's slot order is not in the file (the GLB carries no point attributes but `_REGION_*`): the app
    pairs it by position (matchRing).
"""
import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys

import bpy
import numpy as np
from mathutils import Vector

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
sv = load("seat_v2", os.path.join(HERE, "seat_v2.py"))
V2 = os.path.join(ROOT, ".tmp", "dogbuild", "v2")
CHAINS = {"ear": ["ear.01.L", "ear.02.L", "ear.03.L"], "tail": ["tail.01", "tail.02", "tail.03", "tail.04", "tail.05"]}
ROOT_BONE = {"ear": "head", "tail": "pelvis"}
SOCKET_REGION = {"ear": "_REGION_EAR_OWN_L", "tail": "_REGION_TAIL_OWN"}
FOLDER = {"ear": "ears", "tail": "tails"}
MM = 0.001             # a Blender unit of the base (mm) in metres


def to_blender(p):
    """glTF (+Y up) to Blender's axes (+Z up), both in metres."""
    return Vector((p[0], -p[2], p[1]))


def socket_seat(package):
    """Per kind: (anchor, the breed's chain length, the body's rim positions; all metres, the anchor on
    Blender's axes),
    read from the packaged detail.glb the way the app reads it."""
    doc, accessor = sv.read_glb(os.path.join(package, "detail.glb"))
    prim = doc["meshes"][0]["primitives"][0]
    positions = accessor(prim["attributes"]["POSITION"]).astype(float)
    triangles = accessor(prim["indices"]).reshape(-1, 3)
    heads = sv.joint_heads(doc, accessor)
    seat = {}
    for kind, chain in CHAINS.items():
        rim = sv.socket_rim(triangles, accessor(prim["attributes"][SOCKET_REGION[kind]]) >= sv.SOCKET_TAG)
        anchor = sv.root_anchor(positions, rim, heads[chain[0]])
        if kind == "tail":
            anchor[0] = heads[chain[0]][0]                     # fitPart: a tail goes on the breed's midline
        seat[kind] = (to_blender(anchor), sv.chain_length([heads[b] for b in chain]), positions[rim])
    return seat


def part_only(obj, kind):
    """A new mesh object in METRES: the left ear's or the tail's faces of a merged part object (k9_piece),
    smooth shaded, with the chain's weights (the root bone's share folded into the first bone, renormalised).
    Trap: the exporter writes Blender units as they are, and the base is modelled in mm (D-UNITS-1); a
    package is metres because the packager converts it, and a catalogue part is not packaged."""
    pieces = [0] * len(obj.data.polygons)
    obj.data.attributes["k9_piece"].data.foreach_get("value", pieces)
    own = cv.PIECES.index("ear-parts" if kind == "ear" else "tail-part")
    faces = [list(p.vertices) for p, piece in zip(obj.data.polygons, pieces)
             if piece == own and (kind == "tail" or p.center.x > 0)]
    used = sorted({v for f in faces for v in f})
    new_id = {v: i for i, v in enumerate(used)}
    mesh = bpy.data.meshes.new(obj.name + "_part")
    mesh.from_pydata([(obj.data.vertices[v].co * MM)[:] for v in used], [], [[new_id[v] for v in f] for f in faces])
    mesh.shade_smooth()   # flat faces would export every quad's corners apart: no rim, no ring
    mesh.update()
    part = bpy.data.objects.new(obj.name + "_part", mesh)
    bpy.context.scene.collection.objects.link(part)
    chain, names = CHAINS[kind], [g.name for g in obj.vertex_groups]
    groups = {b: part.vertex_groups.new(name=b) for b in chain}
    for v in used:
        w = {names[g.group]: g.weight for g in obj.data.vertices[v].groups}
        w[chain[0]] = w.get(chain[0], 0) + w.get(ROOT_BONE[kind], 0)
        total = sum(w.get(b, 0) for b in chain)
        assert total > 1e-6, f"{obj.name}: vertex {v} holds none of its chain"
        for b in chain:
            if w.get(b, 0) > 1e-6:
                groups[b].add([new_id[v]], w[b] / total, "REPLACE")
    return part, len(faces)


def chain_rig(rig, kind, anchor, length):
    """An armature of the chain only, in metres: the part rig's bones with the root's head put on the anchor
    and every joint drawn toward it (one factor) until the chain is `length` joint to joint. Returns (rig,
    the farthest a joint moved in mm)."""
    chain = CHAINS[kind]
    heads = [anchor] + [rig.data.bones[b].head_local * MM for b in chain[1:]]
    tail = rig.data.bones[chain[-1]].tail_local * MM
    factor = length / sum((heads[k + 1] - heads[k]).length for k in range(len(heads) - 1))
    moved = [anchor + (h - anchor) * factor for h in heads]
    shift = max((m - h).length for m, h in zip(moved, heads)) / MM
    heads, tail = moved, anchor + (tail - anchor) * factor
    data = bpy.data.armatures.new(rig.name + "_chain")
    new = bpy.data.objects.new(rig.name + "_chain", data)
    bpy.context.scene.collection.objects.link(new)
    bpy.context.view_layer.objects.active = new
    bpy.ops.object.mode_set(mode="EDIT")
    parent = None
    for k, name in enumerate(chain):
        bone = data.edit_bones.new(name)
        bone.head, bone.tail = heads[k], heads[k + 1] if k + 1 < len(chain) else tail
        bone.align_roll(Vector((0, -1, 0)) if abs(bone.y_axis.z) > 0.9 else Vector((0, 0, 1)))   # the panel's roll rule
        bone.parent, bone.use_connect, parent = parent, False, bone
    bpy.ops.object.mode_set(mode="OBJECT")
    return new, shift


def rim_vertices(triangles):
    """The vertices on an open edge (an edge with no face on its other side)."""
    edges = {(int(t[e]), int(t[(e + 1) % 3])) for t in triangles for e in range(3)}
    return {a for a, b in edges if (b, a) not in edges}


def open_rims(triangles):
    """Boundary loops' vertex counts of a triangle list (edges with no face on their other side)."""
    edges = {(int(t[e]), int(t[(e + 1) % 3])) for t in triangles for e in range(3)}
    step = {a: b for a, b in edges if (b, a) not in edges}
    counts = []
    while step:
        at, n = next(iter(step)), 0
        while at in step:
            at = step.pop(at)
            n += 1
        counts.append(n)
    return counts


def export_part(part_id, out, seat):
    obj = bpy.data.objects[part_id]
    kind = pv.part_shapes.PARTS[part_id]["kind"]
    anchor, length, body_rim = seat[kind]
    part, quads = part_only(obj, kind)
    rig, shift = chain_rig(obj.parent, kind, anchor, length)
    part.parent = rig
    arm = part.modifiers.new("Armature", "ARMATURE")
    arm.object = rig
    sub = part.modifiers.new("Subdivision", "SUBSURF")
    sub.levels = sub.render_levels = 2
    folder = os.path.join(out, FOLDER[kind], part_id)
    os.makedirs(folder, exist_ok=True)
    for o in bpy.context.scene.objects:
        o.select_set(o in (part, rig))
    glb = os.path.join(folder, "1.glb")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
                              export_skins=True, export_morph=False, export_animations=False, export_materials="NONE")
    doc, accessor = sv.read_glb(glb)
    prim = doc["meshes"][0]["primitives"][0]
    triangles = accessor(prim["indices"]).reshape(-1, 3)
    heads = sv.joint_heads(doc, accessor)
    joints = [doc["nodes"][j]["name"] for j in doc["skins"][0]["joints"]]
    rims = open_rims(triangles)
    # The app's placement: root joint to the anchor, scaled by chain length; then how far the part's open
    # ring is from the body's rim (seatRing pulls it the rest of the way).
    scale = length / sv.chain_length([heads[b] for b in CHAINS[kind]])
    positions = accessor(prim["attributes"]["POSITION"]).astype(float)
    ring = positions[sorted(rim_vertices(triangles))]
    gap = np.max([np.min(np.linalg.norm(body_rim - p, axis=1)) for p in ring]) * 1000
    v1 = json.load(open(os.path.join(ROOT, "catalogue", FOLDER[kind], part_id, "1.json"), encoding="utf-8"))
    item = {k: v for k, v in v1.items() if k not in ("minThicknessM", "printNote")}   # not measured here
    item.update(lengthReferenceM=round(length, 4), cageQuads=quads, triangles=len(triangles))
    shot = os.path.join(V2, "parts", f"{part_id}_34_smooth.png")
    if os.path.exists(shot):
        shutil.copyfile(shot, os.path.join(folder, "1.png"))
    else:
        item.pop("thumbnail", None)
    with open(os.path.join(folder, "1.json"), "w", encoding="utf-8", newline="\n") as file:
        file.write(json.dumps(item, indent=2) + "\n")
    problems = []
    if joints != CHAINS[kind]:
        problems.append(f"joints {joints}")
    if rims != [len(body_rim)]:
        problems.append(f"open rims {rims}, the body's socket rim has {len(body_rim)}")
    if abs(scale - 1) > 1e-3:
        problems.append(f"the app would scale it by {scale:.4f}")
    return {"quads": quads, "triangles": len(triangles), "openRims": rims, "appScale": round(scale, 4),
            "pivotShiftMm": round(shift, 1), "ringGapMm": round(float(gap), 2), "problems": problems}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=os.path.join(V2, "catalogue"))
    args = parser.parse_args(argv)
    out = os.path.abspath(args.out)
    assert os.path.commonpath([out, os.path.join(ROOT, "catalogue")]) != os.path.join(ROOT, "catalogue"), "never into catalogue/"
    breeds = json.load(open(os.path.join(V2, "breeds", "breeds.json"), encoding="utf-8"))
    seat = socket_seat(os.path.join(V2, "breeds", "base-v2", breeds["base-v2"]["live"][:12]))
    bpy.ops.wm.open_mainfile(filepath=os.path.join(V2, "parts_v2.blend"))
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(os.path.join(ROOT, "catalogue"), out, ignore=shutil.ignore_patterns("ears", "tails", "index.json"))
    report = {p: export_part(p, out, seat) for p in pv.part_shapes.PARTS}
    subprocess.run(["node", os.path.join(ROOT, "tools", "build-catalogue-index.mjs"), out], cwd=ROOT, check=True)
    ok = not any(r["problems"] for r in report.values())
    print(json.dumps({"k9": "export-parts-v2", "ok": ok, "out": out, "parts": report}))
    sys.exit(0 if ok else 1)


main()
