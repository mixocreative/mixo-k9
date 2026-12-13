"""
MAKE BREED - a new breed from the MASTER CAGE (the draft Labrador's) and a reference surface.
Every breed made here has the Labrador cage's topology and vertex order, so paint, regions, weights
and fit sliders mean the same thing on every dog.

  B = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python blender/make_breed.py --
  B "French Bulldog" [--reference blender/reference/french-bulldog_hunyuan.glb] [--force] [--no-package]

What it does, in dogs.blend (blender/placeholder/dogs.blend, the one file for all dogs, D-BLEND-1):
  1. Refuses if the breed's collection exists (it may hold hand edits); --force rebuilds it.
  2. Copies the master cage and the Labrador's fitted joints into a new dog (K9 panel's new_dog).
  3. Measures both dogs the same way (paws, belly, back, nose, width) and stretches cage and joints
     piece by piece so those landmarks meet: the pose-and-proportion match.
  4. Shrinkwraps the cage's smooth surface onto the reference (loops kept, moves evened out).
  5. Rebuilds every fit shape key as the master's move, scaled to this dog. Weights, regions, the
     ear-own / tail-own masks and colours come with the copy.
  6. Keeps the reference in a hidden collection "Reference <Breed>", saves (dated backup first),
     Checks, exports <dogs.blend folder>/k9_out/<breed-id>/detail.glb and packages breeds/<breed-id>/
     titled "<Breed> (draft)". Pictures: blender/reference/compare/<breed-id>/.
It prints one JSON line with the faults it can see (crossings at rest or at a slider's end, Check
problems). It cannot see whether the dog LOOKS like its breed: read the compare pictures.

Traps:
  - The reference must stand like the master: nose to -Y, Z up, paws on Z = 0, four legs apart.
    measure() finds the paws as the two clumps of surface near the ground; a sitting or lying
    reference, or one whose tail touches the ground, is measured wrong.
  - Nearest-point wrapping cannot make an erect ear from a drop ear or curl a tail: those are the
    swappable parts' job (D-PARTS-1). A flat face (Pug, French Bulldog, Shih Tzu) folds the long
    muzzle's loops into a short one: expect to tidy the muzzle by hand and say so in breeds/README.md.
  - The joints are stretched with the cage, not found in the reference.
"""

import importlib.util
import json
import os
import subprocess
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.dont_write_bytecode = True


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cage = load("make_labrador_cage", os.path.join(HERE, "placeholder", "make_labrador_cage.py"))
ph, k9 = cage.ph, cage.k9
MASTER = ph.BREED


def measure(points):
    """Landmarks of a standing dog from its surface points alone, so the master and a reference are
    measured by one rule: y of nose, forepaws, hind paws, rear of the hind paws and tail tip; z of
    the ground, the underline and the back between the legs, and the top of the head; trunk width."""
    p = np.asarray(points, float)
    tall = p[:, 2].max()
    feet = np.sort(p[p[:, 2] < 0.04 * tall][:, 1])
    gap = np.diff(feet).argmax()                             # the widest empty stretch parts fore from hind
    front, hind = feet[:gap + 1], feet[gap + 1:]
    core = p[np.abs(p[:, 0]) < 0.04 * tall]
    lo, hi = front.max() + 0.02 * tall, hind.min() - 0.02 * tall
    slabs = [core[(core[:, 1] >= a) & (core[:, 1] < b)][:, 2] for a, b in zip(np.linspace(lo, hi, 9)[:-1], np.linspace(lo, hi, 9)[1:])]
    slabs = [z for z in slabs if len(z)]
    trunk = p[(p[:, 1] > lo) & (p[:, 1] < hi) & (p[:, 2] > 0.5 * tall)]
    return {"y": [p[:, 1].min(), front.mean(), hind.mean(), hind.max(), p[:, 1].max()],
            "z": [0.0, float(np.median([z.min() for z in slabs])), float(np.median([z.max() for z in slabs])), tall],
            "width": float(np.quantile(np.abs(trunk[:, 0]), 0.98))}


def warp(master, breed):
    """The piecewise stretch that carries the master's landmarks onto the breed's: points -> points."""
    def stretch(points):
        p = np.asarray(points, float)
        out = p.copy()
        out[:, 0] = p[:, 0] * breed["width"] / master["width"]
        for axis in (1, 2):                                  # outside the outer landmarks the end pieces carry on
            a, b = np.array(master["yz"[axis - 1]]), np.array(breed["yz"[axis - 1]])
            out[:, axis] = np.interp(p[:, axis], a, b)
            for end, near in ((0, 1), (-1, -2)):
                beyond = (p[:, axis] - a[end]) * (1 if end else -1) > 0
                out[beyond, axis] = b[end] + (p[beyond, axis] - a[end]) * (b[end] - b[near]) / (a[end] - a[near])
        return out
    return stretch


def reference_points(objects):
    return np.concatenate([[obj.matrix_world @ v.co for v in obj.data.vertices] for obj in objects])


def make_breed(name, reference_path, force=False, package=True):
    breed_id = k9.breed_folder(name)
    report = {"k9": "make-breed", "breed": name, "id": breed_id, "ok": False}
    bpy.ops.wm.open_mainfile(filepath=ph.BLEND)
    if name == MASTER:
        report["error"] = f"'{MASTER}' is the master cage; seed it with make_labrador_cage.py."
        return report
    old = bpy.data.collections.get(name)
    if old and not force:
        report["error"] = f"'{name}' is already in dogs.blend and may hold hand edits. Nothing was changed. --force rebuilds it."
        return report
    report["backup"] = k9.backup_blend()
    if old:
        for obj in list(old.objects):
            bpy.data.objects.remove(obj)
        bpy.data.collections.remove(old)

    master_coll = k9.find_dog(MASTER)
    master_rig, master_body = k9.dog_rig(master_coll), master_coll.all_objects[ph.BODY]
    reference = cage.load_reference(reference_path, f"{cage.REFERENCE} {name}")
    before, after = measure(cage.smooth_coords(master_body)), measure(reference_points(reference))
    stretch = warp(before, after)
    report["landmarks"] = {"master": before, "reference": after}

    coll = k9.new_dog(name)
    rig = k9.dog_rig(coll)
    joints = {b.name: (stretch([b.head_local])[0], stretch([b.tail_local])[0]) for b in master_rig.data.bones}
    with k9.edit_bones(rig) as bones:
        for bone in bones:
            bone.head, bone.tail = joints[bone.name]
    body = master_body.copy()
    body.data = master_body.data.copy()
    body.name = body.data.name = f"{name}_body"
    coll.objects.link(body)
    body.parent = rig
    for md in body.modifiers:
        if md.type == "ARMATURE":
            md.object = rig

    # The master's fit keys as moves, then a bare cage to reshape.
    keys = master_body.data.shape_keys.key_blocks
    rest = np.array([v.co for v in keys[0].data])
    moves = {key.name: np.array([v.co for v in key.data]) - rest for key in keys[1:]}
    body.shape_key_clear()
    stretched = stretch(rest)                                # one-to-one, so it cannot cross itself
    body.data.vertices.foreach_set("co", stretched.ravel())
    body.data.update()
    tall = after["z"][3]
    report["meanWrapMoveM"] = round(cage.shrinkwrap(body, reference, rounds=10, reach=0.12 * tall), 4)
    edges = np.array([e.vertices[:] for e in body.data.edges])
    radius = max(0.05 * tall, 0.02)

    def set_cage(points):
        body.data.vertices.foreach_set("co", np.asarray(points, np.float32).ravel())
        body.data.update()

    def hold(amount, hits):
        """`amount` (per cage vertex, 0..1) put to 0 near the crossings `hits`, eased out along the edges."""
        smooth = cage.smooth_coords(body)[:len(amount)]
        near = (np.linalg.norm(smooth[:, None] - np.array(hits)[None], axis=2) < radius).any(axis=1)
        amount = np.where(near, 0.0, amount)
        for _ in range(2):
            low = amount.copy()
            for a, b in ((0, 1), (1, 0)):
                np.minimum.at(low, edges[:, a], 0.5 + 0.5 * amount[edges[:, b]])
            amount = np.minimum(amount, low)
        return amount

    def settle(place, tries=6):
        """Shrink `place(amount)` back towards the safe shape near crossings until none are left
        (or tries run out). Returns (cage points, crossings left, share of the cage held back)."""
        amount = np.ones(len(stretched))
        for _ in range(tries):
            set_cage(place(amount))
            hits = ph.self_hits(cage.evaluated_mesh(body), where=True)
            if not hits:
                break
            amount = hold(amount, hits)
        return place(amount), len(hits), round(float((amount < 1).mean()), 3)

    # Nearest-point wrapping folds the cage where the reference is fused or thin (between toes, at
    # the lips): there the stretched master is kept instead of the wrap.
    wrapped = ph.coords(body.data).copy()
    co, left, held = settle(lambda amount: stretched + (wrapped - stretched) * amount[:, None])
    report["crossings"] = {"rest": left} if left else {}
    report["wrapHeldBack"] = held
    set_cage(co)
    ground = cage.smooth_coords(body)[:, 2].min()            # paws on the plate
    co[:, 2] -= ground
    set_cage(co)

    scale = np.array([after["width"] / before["width"], (after["y"][2] - after["y"][1]) / (before["y"][2] - before["y"][1]),
                      after["z"][2] / before["z"][2]])
    ends = {}
    for key_name, move in moves.items():                     # a fit move is held back the same way
        ends[key_name], left, held = settle(lambda amount, move=move: co + move * scale * amount[:, None], tries=4)
        if left:
            report["crossings"][key_name] = left
    set_cage(co)
    body.shape_key_add(name=keys[0].name)
    for key_name, end in ends.items():
        key = body.shape_key_add(name=key_name)
        key.data.foreach_set("co", end.astype(np.float32).ravel())
        key.value = 0.0                                      # Blender 5 starts a new key at 1.0
    report["cage"] = cage.counts(body.data)
    report["withersM"] = round(float(cage.smooth_coords(body)[:, 2].max() * before["z"][2] / before["z"][3]), 3)

    folder = os.path.join(HERE, "reference", "compare", breed_id)
    others = [(obj, obj.hide_render) for obj in bpy.data.objects if obj not in (body, rig, *reference)]
    for obj, _ in others:                                    # every other dog stands on the same spot
        obj.hide_render = True
    cage.render_comparison(body, rig, reference, folder)
    for obj, was in others:
        if obj.name in bpy.data.objects:
            obj.hide_render = was
    rig.hide_render = False
    bpy.ops.wm.save_mainfile()
    report["check"] = k9.check_dog(coll)
    exported = k9.export_dogs([coll], k9.DEFAULT_OUT)
    report["glb"] = exported["dogs"][0]["file"]
    report["compare"] = folder
    if package and exported["ok"]:
        done = subprocess.run(f'npm run package:breed -- "{os.path.dirname(report["glb"])}" --id {breed_id} --title "{name} (draft)"',
                              cwd=REPO, shell=True, capture_output=True, text=True)
        report["package"] = (done.stdout + done.stderr).strip().splitlines()[-4:]
        exported["ok"] = done.returncode == 0
    report["ok"] = exported["ok"] and not k9.errors_of(report["check"])
    return report


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    value = lambda flag: args[args.index(flag) + 1] if flag in args else None
    ph.BLEND = value("--blend") or ph.BLEND
    try:
        name = args[0]
        path = value("--reference") or os.path.join(HERE, "reference", f"{k9.breed_folder(name)}_hunyuan.glb")
        out = make_breed(name, path, "--force" in args, "--no-package" not in args)
    except Exception:
        import traceback
        out = {"k9": "make-breed", "ok": False, "error": traceback.format_exc()}
    print(json.dumps(out, default=float))
    sys.stdout.flush()
    sys.exit(0 if out["ok"] else 1)
