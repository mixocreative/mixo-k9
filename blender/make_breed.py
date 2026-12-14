"""
MAKE BREED - a new breed from the MASTER CAGE (the draft Labrador's) and a reference surface.
Every breed made here has the Labrador cage's topology and vertex order, so paint, regions, weights
and fit sliders mean the same thing on every dog.

  B = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python blender/make_breed.py --
  B "French Bulldog" [--reference blender/reference/french-bulldog_hunyuan.glb] [--force] [--no-package]

What it does, in dogs.blend (blender/placeholder/dogs.blend, the one file for all dogs, D-BLEND-1):
  1. Refuses if the breed's collection exists (it may hold hand edits); --force rebuilds it.
  2. Copies the master cage and the Labrador's fitted joints into a new dog (K9 panel's new_dog).
  3. Finds the same landmarks on both dogs (breed_landmarks.py: nose, stop, skull, jaw, back, belly,
     widths, each leg, tail) and warps cage and joints smoothly so they meet: head, limbs and
     proportions arrive near the reference BEFORE any wrapping. Eyes and nose pad keep their form.
  4. Shrinkwraps the cage's smooth surface onto the reference (loops kept, moves evened out), but
     not onto the reference's ears and tail: those are swappable parts.
  5. Rebuilds every fit shape key as the master's move, scaled to this dog. Weights, regions, the
     ear-own / tail-own masks and colours come with the copy.
  6. Adds the detail layer: a Multires modifier (2 levels) in the Subdivision's place, its surface
     set onto the reference (make_labrador_cage.add_detail). The cage stays the editable base mesh.
  7. Keeps the reference in a hidden collection "Reference <Breed>", saves (dated backup first),
     Checks, exports <dogs.blend folder>/k9_out/<breed-id>/detail.glb, writes breed.json beside it
     (the breed's default ear and tail parts) and packages breeds/<breed-id>/ titled
     "<Breed> (draft)". Pictures (side, three-quarter, head): blender/reference/compare/<breed-id>/.
It prints one JSON line with the faults it can see (crossings at rest or at a slider's end, Check
problems). It cannot see whether the dog LOOKS like its breed: read the compare pictures.

Traps:
  - The reference must stand like the master: nose to -Y, Z up, paws on Z = 0, four legs apart.
    cage.measure() finds the paws as the two clumps of surface near the ground; a sitting or lying
    reference, or one whose tail touches the ground, is measured wrong.
  - The cage's ears and tail stay the Labrador's (warped): an erect ear or a curled tail is a
    swappable part (D-PARTS-1), named per breed in DEFAULT_PARTS below.
  - A head the landmarks cannot read (coat, or turned to one side) folds or comes out a duck's:
    list the breed in HEAD_UNREADABLE. A tail curled on the croup: TAIL_OVER_BACK. Both below.
  - The joints are warped with the cage, not found in the reference.
  - Never run two of these at once on one breed: both write blender/reference/compare/<id>/ and the
    second render fails with "cannot save".
  - `k9 package` refuses a rebuilt breed under its old id when the new shape triangulates
    differently (topologyRevision): the K9 export splits each quad on its shorter diagonal.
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
# Per-breed tweak: how many times the detail layer's moves are evened out (cage.add_detail). A long or
# curly coat comes out of the generator as lumps and strands; more evening leaves the form under it.
# Breeds whose reference carries its tail curled ON the croup: the wrap must not take the curl's
# underside for back (breed_landmarks.tail_and_ears). Only these: see the trap there.
TAIL_OVER_BACK = {"pug", "shiba-inu", "pomeranian", "shih-tzu", "maltese"}
# The catalogue ear and tail a new dog of the breed starts with in the app (manifest `defaultParts`).
# The cage's own ears and tail are the Labrador's, warped; "Breed's own" stays selectable. A kind
# left out starts with the breed's own. Written to k9_out/<id>/breed.json, which `k9 package` reads.
DEFAULT_PARTS = {
    "golden-retriever": {"tail": "tail-plume"}, "german-shepherd": {"ear": "ear-erect", "tail": "tail-saber"},
    "french-bulldog": {"ear": "ear-erect", "tail": "tail-bob"}, "pug": {"ear": "ear-button", "tail": "tail-curled"},
    "dachshund": {"ear": "ear-pendant"}, "chihuahua": {"ear": "ear-erect"}, "toy-poodle": {"ear": "ear-pendant", "tail": "tail-bob"},
    "pomeranian": {"ear": "ear-erect", "tail": "tail-plume"}, "shih-tzu": {"ear": "ear-pendant", "tail": "tail-plume"},
    "beagle": {"ear": "ear-pendant"}, "corgi": {"ear": "ear-erect", "tail": "tail-bob"},
    "border-collie": {"ear": "ear-button", "tail": "tail-plume"}, "cocker-spaniel": {"ear": "ear-pendant"},
    "great-dane": {"tail": "tail-saber"}, "miniature-schnauzer": {"ear": "ear-button", "tail": "tail-bob"},
    "shiba-inu": {"ear": "ear-erect", "tail": "tail-curled"}, "bernese": {"tail": "tail-plume"},
    "maltese": {"ear": "ear-pendant", "tail": "tail-plume"}, "greyhound": {"ear": "ear-rose", "tail": "tail-saber"},
    "yorkshire-terrier": {"ear": "ear-erect"},
}
# Breeds whose reference head cannot be read: coat (a ball of it, or beard and brows) with no stop, jaw or eye to find, or
# (Border Collie) a head turned to one side, so its middle line is not on the middle plane. They keep
# the master's head, placed by nose, skull top and nape, not wrapped (fit_to_reference `head_marks`).
HEAD_UNREADABLE = {"pomeranian", "shih-tzu", "maltese", "border-collie", "miniature-schnauzer"}
COAT = {"golden-retriever": 14, "bernese": 14, "border-collie": 12, "cocker-spaniel": 12, "toy-poodle": 14, "pomeranian": 24,
        "shih-tzu": 20, "maltese": 20, "yorkshire-terrier": 16, "miniature-schnauzer": 12, "corgi": 10, "german-shepherd": 10}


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
    cage.swap_smoothing(body, "SUBSURF")                     # the master's detail layer is the Labrador's: not this dog's
    report.update(cage.fit_to_reference(body, rig, reference, coat=COAT.get(breed_id, 6), tail_over_back=breed_id in TAIL_OVER_BACK,
                                        wrap_head=breed_id not in HEAD_UNREADABLE, head_marks=breed_id not in HEAD_UNREADABLE))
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
    authored = os.path.join(os.path.dirname(report["glb"]), "breed.json")   # what only a person can say; `k9 package` copies it into the manifest
    with open(authored, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"defaultParts": DEFAULT_PARTS[breed_id]} if breed_id in DEFAULT_PARTS else {}, f, indent=2)
        f.write("\n")
    report["defaultParts"] = DEFAULT_PARTS.get(breed_id, {})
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
