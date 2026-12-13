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
    cage.measure() finds the paws as the two clumps of surface near the ground; a sitting or lying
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
# Per-breed tweak: breeds whose head is near enough the Labrador's to be wrapped onto the reference.
# Every other breed keeps the master's head, placed and sized: wrapping a long drop-eared head onto a
# flat face, a fox head or a coat of curls folds it. Those heads are a person's job in dogs.blend.
HEAD_LIKE_MASTER = {"golden-retriever", "beagle"}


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
    coll = k9.new_dog(name)
    rig = k9.dog_rig(coll)
    with k9.edit_bones(rig) as bones:                        # the Labrador's fitted joints, then stretched below
        for bone in bones:
            bone.head, bone.tail = master_rig.data.bones[bone.name].head_local, master_rig.data.bones[bone.name].tail_local
    body = master_body.copy()
    body.data = master_body.data.copy()
    body.name = body.data.name = f"{name}_body"
    coll.objects.link(body)
    body.parent = rig
    for md in body.modifiers:
        if md.type == "ARMATURE":
            md.object = rig
    report["headWrapped"] = breed_id in HEAD_LIKE_MASTER
    report.update(cage.fit_to_reference(body, rig, reference, wrap_head=report["headWrapped"]))
    report["cage"] = cage.counts(body.data)

    folder = os.path.join(HERE, "reference", "compare", breed_id)
    others = [(obj, obj.hide_render) for obj in bpy.data.objects if obj not in (body, rig, *reference)]
    for obj, _ in others:                                    # every other dog stands on the same spot
        obj.hide_render = True
    cage.render_comparison(body, rig, reference, folder)
    for obj, was in others:
        if obj.name in bpy.data.objects:
            obj.hide_render = was
    rig.hide_render = False
    cage.thin_reference(reference)
    bpy.ops.wm.save_mainfile()
    report["check"] = k9.check_dog(coll)
    exported = k9.export_dogs([coll], k9.DEFAULT_OUT)
    report["glb"] = exported["dogs"][0]["file"]
    report["compare"] = folder
    if report["crossings"]:                                  # the Labrador seed's gate, for every breed
        report["error"] = "The smooth surface passes through itself (see crossings), so the app would rebuild every export. Not packaged."
        return report
    if package and exported["ok"]:
        done = subprocess.run(f'npm run package:breed -- "{os.path.dirname(report["glb"])}" --id {breed_id} --title "{name} (draft)"',
                              cwd=REPO, shell=True, capture_output=True, text=True)
        report["package"] = (done.stdout + done.stderr).strip().splitlines()[-4:]
        index = os.path.join(REPO, "breeds", "breeds.json")  # the app opens on the first breed: the Labrador
        with open(index, encoding="utf-8") as f:
            breeds = json.load(f)
        first = [k for k in breeds if k.startswith("labrador")]
        with open(index, "w", encoding="utf-8", newline="\n") as f:
            json.dump({k: breeds[k] for k in first + [k for k in breeds if k not in first]}, f, indent=2)
            f.write("\n")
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
