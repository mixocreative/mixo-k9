"""COMPARE SHOTS - the fixed close-ups of the quality pass, rendered from one build. Blender 5.2.

  B --python blender/base_v2/compare_shots.py -- --base BASE.blend --parts PARTS.blend --out DIR [--wire]

Job: the same camera, pose and key for every shot, so review_sheet.py --step quality can put an old build
(`.tmp/dogbuild/v2-before/`) beside the new one: the open mouth short and long (side, 3/4, from below), the
eye close up, the short muzzle at rest in 3/4, the trunk side and 3/4 (its shoulder and hip faces, with --wire),
the drop and pendant ears, the saber tail at its wag.
--wire lays the posed cage's edges over each shot (for working; the owner's sheet is without).
"""
import argparse
import importlib.util
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("face_rig_v2", os.path.join(HERE, "face_rig_v2.py"))
fr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fr)
_spec = importlib.util.spec_from_file_location("cage_v2", os.path.join(HERE, "cage_v2.py"))
cv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cv)

# name: (shape key or None, pose, camera position, look-at, ortho scale) mm
BASE_SHOTS = {
    "open-short_side": ("fit.muzzle-length.min", "open", (900, -470, 640), (0, -470, 630), 240),
    "open-short_34": ("fit.muzzle-length.min", "open", (900, -1000, 760), (0, -480, 630), 240),
    "open-short_under": ("fit.muzzle-length.min", "open", (500, -1100, 200), (0, -480, 600), 240),
    "open-long_side": ("fit.muzzle-length.max", "open", (900, -520, 640), (0, -520, 630), 300),
    "open-long_34": ("fit.muzzle-length.max", "open", (900, -1050, 760), (0, -520, 630), 300),
    "open-rest_side": (None, "open", (900, -470, 640), (0, -470, 630), 240),
    "open-rest_34": (None, "open", (900, -1000, 760), (0, -480, 630), 240),
    "eye": (None, None, (700, -900, 800), (40, -452, 680), 70),
    "eye-blink": (None, "blink", (700, -900, 800), (40, -452, 680), 70),
    "short_34": ("fit.muzzle-length.min", None, (1300, -1500, 950), (0, -450, 640), 300),
    "rest_34": (None, None, (1300, -1500, 950), (0, -450, 640), 300),
    "short_side": ("fit.muzzle-length.min", None, (900, -470, 640), (0, -470, 630), 240),
    "short_front": ("fit.muzzle-length.min", None, (0, -1500, 640), (0, -470, 640), 240),
    "short_top": ("fit.muzzle-length.min", None, (0, -470, 1500), (0, -470, 640), 240),
    "body_side": (None, None, (1500, -40, 420), (0, -40, 420), 950),        # shoulder and hip faces (with --wire)
    "body_34": (None, None, (1200, 1100, 1000), (0, 0, 400), 950),
}
# part collection: [(name, pose turns spread like make_parts_v2.POSES, camera position, look-at, scale)]
PART_SHOTS = {
    "ear-drop": [("front", None, (0, -1500, 700), (0, -380, 660), 300), ("34", None, (1100, -1300, 900), (0, -380, 660), 300)],
    "ear-pendant": [("front", None, (0, -1500, 700), (0, -380, 660), 300), ("34", None, (1100, -1300, 900), (0, -380, 660), 300)],
    "tail-saber": [("wag_top", "wag", (0, 380, 2000), (0, 380, 460), 520), ("wag_34", "wag", (1300, 1500, 900), (0, 380, 460), 520)],
    "tail-plume": [("34", None, (1300, 1500, 900), (0, 380, 460), 520)],
}
TAIL_BONES = ["tail.01", "tail.02", "tail.03", "tail.04", "tail.05"]


def setup():
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.render.resolution_x = scene.render.resolution_y = 700
    cam = bpy.data.objects.get("shotcam") or bpy.data.objects.new("shotcam", bpy.data.cameras.new("shotcam"))
    if cam.name not in scene.collection.objects:
        scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type, cam.data.clip_end = "ORTHO", 20000
    return scene, cam


# What the app paints there (research/colour-layers-design.md), so a shot reads as a face: skin, eye, nose
# leather, tongue, gums. Tinted by piece and group, the same way on an old and a new build.
TINTS = {"skin": (0.80, 0.78, 0.74, 1), "eye": (0.12, 0.08, 0.05, 1), "nose": (0.16, 0.14, 0.13, 1),
         "tongue": (0.82, 0.42, 0.46, 1), "gums": (0.55, 0.32, 0.33, 1), "lips": (0.22, 0.19, 0.18, 1), "rims": (0.18, 0.15, 0.14, 1)}


def tint(obj):
    """One material per tint; each face takes the tint of its piece (eyeballs, tongue) or of the group all
    its corners are in (nose; mouth.upper / mouth.lower: gums and cavity, and lips where such a face
    touches the skin)."""
    mesh = obj.data
    mesh.materials.clear()
    for name, rgba in TINTS.items():
        mat = bpy.data.materials.new("tint." + name)
        mat.diffuse_color = rgba
        mesh.materials.append(mat)
    names = list(TINTS)
    piece = [0] * len(mesh.polygons)
    mesh.attributes["k9_piece"].data.foreach_get("value", piece)
    members = lambda *groups: {v for g in groups for v in fr.group(obj, g)}
    nose, mouth = members("nose"), members("mouth.upper", "mouth.lower")
    margin = members(*(f"lid.margin.{l}.{s}" for l in ("upper", "lower") for s in "LR"))
    lids = margin | members(*(f"lid.{l}.{s}" for l in ("upper", "lower") for s in "LR"), "eye.lid-faces.L", "eye.lid-faces.R")
    kinds = []
    for poly, p in zip(mesh.polygons, piece):
        vs = set(poly.vertices)
        kind = {"eyeballs": "eye", "tongue": "tongue"}.get(cv.PIECES[p], "skin")
        if kind == "skin" and vs <= nose:
            kind = "nose"
        elif kind == "skin" and vs <= mouth:
            kind = "gums"
        elif kind == "skin" and vs <= lids:
            kind = "rims"           # the lids: dark rims, as a dog's are
        kinds.append(kind)
    skin = {v for poly, k in zip(mesh.polygons, kinds) if k == "skin" for v in poly.vertices}
    kinds = ["lips" if k == "gums" and set(poly.vertices) & skin else k for poly, k in zip(mesh.polygons, kinds)]
    index = [names.index(k) for k in kinds]
    mesh.polygons.foreach_set("material_index", index)


def wire_of(obj):
    """The posed cage's edges: the object's copy without its Subdivision, a Wireframe last, all black."""
    w = obj.copy()
    w.data = obj.data.copy()
    w.data.materials.clear()
    black = bpy.data.materials.new("wire")
    black.diffuse_color = (0.05, 0.05, 0.05, 1)
    for _ in TINTS:              # one per tint slot, so every face's material index finds black
        w.data.materials.append(black)
    bpy.context.scene.collection.objects.link(w)
    for m in list(w.modifiers):
        if m.type == "SUBSURF":
            w.modifiers.remove(m)
    lines = w.modifiers.new("Wireframe", "WIREFRAME")
    lines.thickness, lines.use_replace = 0.5, True
    return w


def shoot(scene, cam, shown, at, look, scale, path):
    for o in scene.objects:
        if o.type == "MESH":
            o.hide_render = o not in shown
    cam.location = at
    cam.rotation_euler = (Vector(look) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = scale
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def base_shots(path, out, wire):
    bpy.ops.wm.open_mainfile(filepath=path)
    scene, cam = setup()
    body = bpy.data.objects["BaseV2_body"]
    rig = body.parent
    tint(body)
    shown = [body] + ([wire_of(body)] if wire else [])
    fr.JAW_OPEN_DEG = abs(fr.JAW_OPEN_DEG) * fr.jaw_sign(rig, body)     # as make_base_v2.face_gates sets it
    for name, (key, posed, at, look, scale) in BASE_SHOTS.items():
        for obj in shown[1:]:    # the wire's copy of the mesh has its own copy of the keys
            for kb in obj.data.shape_keys.key_blocks[1:]:
                kb.value = 1.0 if kb.name == key else 0.0
        if posed == "blink":     # the build's blink turn (set_blink) is not saved in the .blend: solve it again
            fr.set_blink(rig, body, fr.BLINK_BELOW, 0.02)
        turns = {"open": fr.mouth_open_turns(), "blink": {**fr.blink_turns("L"), **fr.blink_turns("R")}}.get(posed, {})
        rest = fr.set_state(body, rig, key, turns)      # joints fitted to the key, as the app poses a fitted dog
        shoot(scene, cam, shown, at, look, scale, os.path.join(out, f"{name}.png"))
        fr.reset_state(body, rig, rest)


def part_shots(path, out, wire):
    bpy.ops.wm.open_mainfile(filepath=path)
    scene, cam = setup()
    for pid, shots in PART_SHOTS.items():
        obj = bpy.data.objects.get(pid)
        if obj is None:
            continue
        tint(obj)
        shown = [obj] + ([wire_of(obj)] if wire else [])
        for name, posed, at, look, scale in shots:
            fr.pose(obj.parent, {b: ("Z", 35.0 / len(TAIL_BONES)) for b in TAIL_BONES} if posed == "wag" else {})
            shoot(scene, cam, shown, at, look, scale, os.path.join(out, f"{pid}_{name}.png"))
        fr.pose(obj.parent, {})


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--base")
    p.add_argument("--parts")
    p.add_argument("--out", required=True)
    p.add_argument("--wire", action="store_true")
    args = p.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    if args.base:
        base_shots(args.base, args.out, args.wire)
    if args.parts:
        part_shots(args.parts, args.out, args.wire)


main()
