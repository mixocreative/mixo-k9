"""
POSES - poses the packaged dog as pose_table.py says, measures what rests on the floor, renders it,
and writes the catalogue items. Blender 5.2, headless, EEVEE.

  B = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python blender/poses/make_poses.py --
  $B                      measure every pose, print the table, write nothing
  $B --only walk,trot     only these
  $B --renders            also blender/poses/renders/<id>_side.jpg and <id>_34.jpg
  $B --write              also catalogue/poses/<id>/1.json + 1.png and blender/poses/poses.report.json
  $B --dump DIR           also DIR/<id>.f32, the posed vertices in the app's axes, for the round trip
                          (tests/slow/pose-roundtrip.slow.ts)

The dog is the live breed of breeds/breeds.json: the same detail.glb the app evaluates, so what is
rendered here is what resolveDogState makes. Nothing in a pose depends on that breed.

A turn reaches a bone exactly as src/engine/pose/solveSkeleton.ts does it: local = rest x (W^-1 D W),
W being the bone's rest rotation in the model. In Blender that is pose_bone.rotation_quaternion =
W^-1 D W. Trap: D is in the MODEL's axes (+Y up, +Z forward); Blender's are (x, -z, y) of those.
"""

import argparse
import importlib.util
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Quaternion, Vector
from mathutils.geometry import convex_hull_2d

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.dont_write_bytecode = True


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


table = load("pose_table", os.path.join(HERE, "pose_table.py"))
shared = load("make_placeholder_labrador", os.path.join(HERE, "..", "placeholder", "make_placeholder_labrador.py"))   # studio, aim

TOUCH_M = 0.004          # skin this close to the floor rests on it: 0.5 mm on a 100 mm print
STABLE_MARGIN_M = 0.010  # the centre of mass must be this far inside the contact outline to stand alone
# The Pose sliders, copied from src/engine/pose/rigControls.ts so a preset renders as the app shows it.
# Trap: a copy. The round trip (--dump) is what catches it drifting from the app.
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
CONTROLS = {
    "headTurn": (-1, 1, [(b, Y, 15) for b in ("neck.01", "neck.02", "head")]),
    "tailLift": (-1, 1, [(b, X, 18) for b in ("tail.01", "tail.02", "tail.03", "tail.04", "tail.05")]),
    "earLift": (0, 1, [("ear.01.L", Z, 50), ("ear.01.R", Z, -50)]),
    "jawOpen": (0, 1, [("jaw", X, 25)]),
}


def turn(axis, deg):
    return Quaternion(axis, math.radians(deg))


def model_quat(value):
    """A table turn (pitch, or (pitch, yaw, roll), degrees) as a quaternion in the model's axes."""
    pitch, yaw, roll = (value, 0, 0) if isinstance(value, (int, float)) else value
    return turn(Y, yaw) @ turn(X, pitch) @ turn(Z, roll)


def expand(bones):
    """The table's bones with every ".LR" key written out as .L and its mirror .R."""
    out = {}
    for name, value in bones.items():
        if name.endswith(".LR"):
            pitch, yaw, roll = (value, 0, 0) if isinstance(value, (int, float)) else value
            out[name[:-1]] = (pitch, yaw, roll)
            out[name[:-2] + "R"] = (pitch, -yaw, -roll)
        else:
            out[name] = value
    return out


def item_path(pose, ext="json", version=None):
    return os.path.join(REPO, "catalogue", "poses", pose["id"], f"{version or pose.get('version', 1)}.{ext}")


def overrides_of(pose):
    """Bone -> model-axes quaternion. A shipped pose's turns come from its released file, untouched."""
    if pose.get("shipped"):
        with open(item_path(pose), encoding="utf8") as f:
            shipped = json.load(f)["pose"]["overrides"]
        return {bone: Quaternion((q[3], q[0], q[1], q[2])) for bone, o in shipped.items() for q in [o["fkDelta"]]}
    return {bone: model_quat(value) for bone, value in expand(pose.get("bones", {})).items()}


def controls_of(pose):
    if pose.get("shipped"):
        with open(item_path(pose), encoding="utf8") as f:
            return json.load(f)["pose"].get("controls", {})
    return pose.get("controls", {})


def composed(pose):
    """What composePose makes: the preset's turns, then each slider's turn on top (control x preset)."""
    deltas = overrides_of(pose)
    for control, value in controls_of(pose).items():
        low, high, turns = CONTROLS[control]
        for bone, axis, deg in turns:
            deltas[bone] = turn(axis, deg * min(high, max(low, value))) @ deltas.get(bone, Quaternion())
    return deltas


# ----------------------------------------------------------------------------------------
# The dog
# ----------------------------------------------------------------------------------------
def open_dog():
    with open(os.path.join(REPO, "breeds", "breeds.json"), encoding="utf8") as f:
        breed, entry = next(iter(json.load(f).items()))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(REPO, "breeds", breed, entry["live"][:12], "detail.glb"))
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = next(o for o in bpy.data.objects if o.type == "MESH" and o.parent == rig)
    for o in [o for o in bpy.data.objects if o not in (rig, body)]:
        bpy.data.objects.remove(o)      # the importer's bone-shape sphere
    rig.hide_render = True
    # Each vertex's strongest bone, to say which part of the dog a point of contact is.
    groups = [g.name for g in body.vertex_groups]
    owner = np.array([groups[max(v.groups, key=lambda g: g.weight).group] for v in body.data.vertices])
    return rig, body, owner, f"{breed}@{entry['live'][:12]}"


def apply_pose(rig, deltas):
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
        d = deltas.get(bone.name)
        if d is None:
            bone.rotation_quaternion = Quaternion()
            continue
        rest = (rig.matrix_world @ bone.bone.matrix_local).to_quaternion()
        bone.rotation_quaternion = rest.inverted() @ Quaternion((d.w, d.x, -d.z, d.y)) @ rest
    bpy.context.view_layer.update()


def posed_points(body):
    mesh = body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    co = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", co)
    mesh.calc_loop_triangles()
    tris = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", tris)
    world = np.array(body.matrix_world, dtype=np.float64)
    points = co.reshape(-1, 3).astype(np.float64) @ world[:3, :3].T + world[:3, 3]
    return points, tris.reshape(-1, 3)


def measure(points, tris, owner):
    """What rests on the floor and whether the dog stands on it.
    Output: touching (bones with skin within TOUCH_M of the lowest point), gaps (bone -> how far its
    lowest skin is above the floor), marginM (how far the centre of
    mass is inside the outline of the contact points; negative = outside, the dog tips over), floorZ."""
    floor = points[:, 2].min()
    low = points[:, 2] - floor < TOUCH_M
    touching = sorted(set(owner[low]))
    a, b, c = (points[tris[:, i]] for i in range(3))
    volumes = np.einsum("ij,ij->i", a, np.cross(b, c))          # 6 x signed tetrahedron volumes
    centre = ((a + b + c) * volumes[:, None]).sum(0) / (4 * volumes.sum())
    contact = [Vector(p[:2]) for p in points[low]]
    hull = [contact[i] for i in convex_hull_2d(contact)]
    margin = -1.0
    if len(hull) >= 3:
        com = Vector(centre[:2])
        # convex_hull_2d winds counter-clockwise: inside is to the left of every edge.
        margin = min((q - p).normalized().cross(com - p) for p, q in zip(hull, hull[1:] + hull[:1]))
    gaps = {bone: float(points[owner == bone, 2].min() - floor) for bone in set(owner)}
    return touching, gaps, float(margin), float(floor)


# ----------------------------------------------------------------------------------------
# Pictures
# ----------------------------------------------------------------------------------------
VIEWS = {"side": (1, 0, 0.08), "34": (0.62, -0.72, 0.30), "top": (0.001, 0.02, 1), "front": (0, -1, 0.1)}


def render(studio, points, path, view, size):
    cam, lights = studio
    low, high = points.min(0), points.max(0)
    target = Vector((low + high) / 2)
    away = Vector(VIEWS[view]).normalized()
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = float(np.linalg.norm(high - low)) * 1.08
    shared.aim(cam, target + away * 6, target)
    sideways = Vector((0, 0, 1)).cross(away).normalized() if abs(away.z) < 0.95 else Vector((1, 0, 0))
    for light, (across, up, back) in zip(lights, ((1.6, 2.2, 2.2), (-2.4, 0.8, 2.0), (-1.2, 2.0, -2.6))):
        shared.aim(light, target + sideways * across + Vector((0, 0, up)) + away * back, target)
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = size
    # Review pictures are JPEG (forty of them, re-made on every change); a thumbnail ships, so it is PNG.
    scene.render.image_settings.file_format = "PNG" if path.endswith(".png") else "JPEG"
    scene.render.image_settings.quality = 88
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


# ----------------------------------------------------------------------------------------
# The catalogue item
# ----------------------------------------------------------------------------------------
def write_item(pose, free_standing):
    path = item_path(pose)
    overrides = {bone: {"fkDelta": [round(q.x, 5), round(q.y, 5), round(q.z, 5), round(q.w, 5)]} for bone, q in overrides_of(pose).items()}
    controls = controls_of(pose)
    if pose.get("shipped"):
        with open(path, encoding="utf8") as f:
            document = json.load(f)["pose"]       # released turns: carried over byte for byte
    else:
        document = {"schemaVersion": "0.1.0", "rigVersion": "0.1.0", "id": pose["id"], "layers": [], "controls": controls, "overrides": overrides}
    bones = list(overrides) + [bone for control in controls for bone, _, _ in CONTROLS[control][2] if bone not in overrides]
    contact = {"touches": pose["touches"], "freeStanding": free_standing}
    if pose.get("note"):
        contact["note"] = pose["note"]
    item = {
        "schemaVersion": "0.1.0", "kind": "pose", "id": pose["id"], "version": pose.get("version", 1),
        "name": {"en": pose["en"], "zh-Hant": pose["zh"], "ja": pose["ja"]},
        **({"needs": {"bones": bones}} if bones else {}),
        "thumbnail": f"{pose.get('version', 1)}.png",
        "groundContact": contact,
        "pose": document,
    }
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf8", newline="\n") as f:
        f.write(json.dumps(item, indent=2, ensure_ascii=False) + "\n")
    # A replaced version stays for the projects that reference it, hidden from the list.
    for version in range(1, pose.get("version", 1)):
        old_path = item_path(pose, version=version)
        with open(old_path, encoding="utf8") as f:
            old = json.load(f)
        if not old.get("retired"):
            old["retired"] = True
            with open(old_path, "w", encoding="utf8", newline="\n") as f:
                f.write(json.dumps(old, indent=2, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default="")
    parser.add_argument("--renders", action="store_true")
    parser.add_argument("--views", default="side,34")
    parser.add_argument("--out", default=os.path.join(HERE, "renders"))
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--dump", default="")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])

    rig, body, owner, breed = open_dog()
    rest, tris = posed_points(body)
    rest_floor = rest[:, 2].min()
    studio = shared.studio() if args.renders or args.write else None
    if args.dump:
        os.makedirs(args.dump, exist_ok=True)
    wanted = [p for p in table.POSES if not args.only or p["id"] in args.only.split(",")]
    report, failed = [], []
    for pose in wanted:
        apply_pose(rig, composed(pose))
        points, _ = posed_points(body)
        touching, gaps, margin, floor = measure(points, tris, owner)
        rig.location.z = rest_floor - floor       # what resolveDogState's lift does: lowest point on the floor
        bpy.context.view_layer.update()
        points[:, 2] += rest_floor - floor
        part_gap = {part: round(min(gaps[bone] for bone in bones) * 1000, 1) for part, bones in table.TOUCH_BONES.items()}
        missing = [part for part in pose["touches"] if part_gap[part] > TOUCH_M * 1000]
        free = margin > STABLE_MARGIN_M
        row = {"id": pose["id"], "touches": pose["touches"], "measuredBones": touching, "marginMm": round(margin * 1000, 1),
               "freeStanding": free, "missing": missing, "gapMm": part_gap}
        report.append(row)
        print("POSE", json.dumps(row))
        if missing:
            failed.append(pose["id"])
        if args.dump:
            # The app's axes: glTF (x, y, z) = Blender (x, z, -y).
            np.stack([points[:, 0], points[:, 2], -points[:, 1]], 1).astype(np.float32).tofile(os.path.join(args.dump, pose["id"] + ".f32"))
        if args.renders:
            for view in args.views.split(","):
                render(studio, points, os.path.join(args.out, f"{pose['id']}_{view}.jpg"), view, (800, 600))
        if args.write and not missing:
            write_item(pose, free)
            render(studio, points, item_path(pose, "png"), "34", (256, 256))
        rig.location.z = 0
    if args.write and not args.only:
        with open(os.path.join(HERE, "poses.report.json"), "w", encoding="utf8", newline="\n") as f:
            f.write(json.dumps({"measuredOn": breed, "touchM": TOUCH_M, "stableMarginM": STABLE_MARGIN_M, "poses": report}, indent=2) + "\n")
    print(json.dumps({"k9": "poses", "poses": len(report), "contactNotFound": failed}))
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
