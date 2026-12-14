# Exporting a dog by hand

How to get a dog out of `blender/placeholder/dogs.blend` and into the app with no help: first with the
K9 panel, then, if the panel is broken, with Blender's own menus. Blender 5.2 LTS. This text is also
inside dogs.blend (Scripting tab > Text Editor > `README_K9`), with the panel beside it (`k9_panel.py`).

## What is in the file

Every dog is one collection, named as the breed ("French Bulldog"). In it:

| Object | What it is | Exported? |
| --- | --- | --- |
| `<Breed>_body` (Labrador: `Labrador_PLACEHOLDER_body`) | **The dog.** One low-poly quad mesh (1,918 quads) with a Multires modifier (2 levels, the detail) and then an Armature modifier. It has the skin weights, the marking regions, the own ear and tail tags and the 30 fit shape keys (`fit.<slider>.min` / `.max`). Exported as its detailed surface (DECISIONS D-MODEL-1). | Yes, baked (below) |
| `<Breed>_rig` | The skeleton, 50 bones. Never rename a bone. | Yes |

The generated reference each dog was shaped on is `<Breed>_target`, in the hidden collection
`Reference <Breed>` (Outliner: tick it to see it). It is never exported.

Dog names and their ids in the app: the id is the name in lower case with dashes (`French Bulldog` is
`french-bulldog`, `Shih Tzu` is `shih-tzu`). One exception: `Labrador` exports to the folder `labrador`
but its package id is **`labrador-placeholder`**, titled "Labrador (draft base mesh)". Every other title
is "<Breed> (draft)".

## Ears may sink into the head, thickness minimums apply

DECISIONS D-EAR-1. An ear (and the tail root) may pass into the head, neck or body; the export unions the
solid. But at an 80 mm print the ear is at least 2.5 mm thick across the flap and 4 mm at the root (an
edited ear must keep a loop round its edge and rounded rims). `make_dog.py` reports `earFlap`, `earRoot`
and `partIntoBody`, and fails a dog below the minimums or with any other self-crossing.

## Why no Mirror modifier

Each dog is one full, exactly symmetric mesh; edit it with X-mirror and Topology Mirror on (saved on in
dogs.blend, with Sculpt X symmetry). A half mesh with a Mirror modifier does not work here:
- Blender forces Multires to the top of the modifier stack (tested: it moves itself above a Mirror), so the
  half mesh would subdivide with an open centre edge and leave a seam ridge down the spine and face.
- Applying a geometry modifier at export clashes with the 30 fit shape keys.

## A. With the K9 panel (the normal way)

1. Open dogs.blend. Scripting tab > Text Editor > choose `k9_panel.py` in the dropdown > Run (Alt+P).
   If the block is missing or old, open `blender/k9_panel.py` from the repo instead.
2. In the 3D View press N > **K9** tab. Choose the dog in the **Dog** dropdown. Press **Check**.
3. The panel shows "Writes to: ...", the full path. Press **Export <dog>** (or **Export all**).
4. The folder now holds `detail.glb`, `export-settings.json` (every option used) and `HOW-TO-USE.txt`.

Without opening Blender (it reads the file as last SAVED):

    npm run export:dog -- "French Bulldog"              (export only, to blender/placeholder/k9_out/french-bulldog/)
    npm run export:dog -- "French Bulldog" --replace    (export, then put it in the app)

or the panel's own command line:

    "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b blender/placeholder/dogs.blend --python blender/k9_panel.py -- --export "French Bulldog"

## B. Where the file goes, and into the app

1. The app's tools read `blender/placeholder/k9_out/<folder>/detail.glb` (`<folder>` is the id, `labrador`
   for the Labrador). If you exported elsewhere, copy `detail.glb` there. `breed.json` in that folder
   (the breed's starting ear and tail part) stays as it is.
2. Package it: `npm run package:breed -- blender/placeholder/k9_out/<folder> --id <id> --title "<title>"`.
   If it refuses with "topologyRevision changed" the dog has new triangles; for a draft, delete
   `breeds/<id>/` and its entry in `breeds/breeds.json`, package, and put `labrador-placeholder` first in
   `breeds.json` again. `npm run export:dog -- "<Breed>" --replace` does all of that in one step.
3. `npm test`.

## C. By hand, if the panel fails

The hard part is the fit shape keys. Blender's glTF exporter drops every shape key when it applies
modifiers, and the dog's detail IS a modifier (Multires). So a copy of the dog is made with the detail
applied, and its shape keys are made again from the original, one per fit key.

### C1. Bake the dog (about 15 minutes)

1. Object Mode. Make sure the rig is in its rest pose (select `<Breed>_rig`, Pose Mode, A, Alt+R, Alt+G,
   Alt+S, back to Object Mode).
2. Click `<Breed>_body`. Object Data properties (green triangle) > Shape Keys. Set every key's Value
   to 0. Untick the pin ("Solo") if it is on. Modifiers (wrench): switch the Armature modifier's
   viewport (screen icon) off.
3. For EACH fit key, in the order of the list (`fit.build.min`, `fit.build.max`, ...; 30 of them):
   set that one key to 1 (all others 0), then Object > Convert > Mesh with **Keep Original** on.
   Rename the new object to the key's exact name. Set the key back to 0.
4. Last, with every key at 0, the same Convert once more: rename that copy `<Breed>_export`. It is the
   resting dog with the detail applied and no shape keys.
5. Select every fit-key copy, then `<Breed>_export` last (it is the active one). Object Data > Shape Keys
   > the small arrow > **Join as Shapes**. Its keys now carry the fit keys' names. Delete the copies.
6. On `<Breed>_export`: Modifiers: add Armature, Object `<Breed>_rig`. Switch the Armature modifier of
   `<Breed>_body` back on.
7. Marking regions. The app reads them as mesh attributes named `_REGION_MARK_CHEST` and so on; the
   dog has them as vertex groups (`region.mark.chest`). With `<Breed>_export` selected, paste this in
   the Python Console (Scripting tab) and press Enter twice:

       import bpy
       o = bpy.context.object
       for g in o.vertex_groups:
           if g.name.startswith(("region.mark.", "region.ear-own.", "region.tail-own")):
               a = o.data.attributes.new("_" + "".join(c if c.isalnum() else "_" for c in g.name).upper(), "FLOAT", "POINT")
               a.data.foreach_set("value", [next((x.weight for x in v.groups if x.group == g.index), 0.0) for v in o.data.vertices])

   Skipping this step still gives a dog that loads, poses and prints; the coat patterns that are laid
   by region (blaze, socks, saddle) will not find their places, and another ear or tail cannot be put on.

### C2. Leave only the dog in the collection

Select `<Breed>_body`, press M > New Collection, name it `not exported`. The breed's collection now
holds `<Breed>_rig` and `<Breed>_export` only. Click the breed's collection in the Outliner so it is the
active collection.

### C3. File > Export > glTF 2.0 (.glb/.gltf)

Name the file `detail.glb`. In the options on the right:

| Section | Setting | Value | Why |
| --- | --- | --- | --- |
| (top) | Format | **glTF Binary (.glb)** | one file |
| Include | Limit to: Active Collection | **on** (everything else in Limit to: off) | this dog only |
| Include | Data: Custom Properties, Cameras, Punctual Lights | off | not read |
| Transform | +Y Up | **on** | glTF's up; the app expects it |
| Data > Mesh | Apply Modifiers | **OFF** | applying modifiers drops every shape key; that is why C1 baked by hand |
| Data > Mesh | UVs, Normals | as they are (on) | |
| Data > Mesh | Attributes | **on** | writes the `_REGION_...` attributes |
| Data > Mesh > Vertex Color | Use Vertex Color | Material (the default) | writes the dog's colours as COLOR_0 |
| Data > Shape Keys | Shape Keys | **on** | the fit sliders |
| Data > Shape Keys | Shape Key Normals | **off** | the app does not read them; they double the file |
| Data > Shape Keys | Shape Key Tangents | off | |
| Data > Armature / Skinning | Skinning | **on** | the bones' hold on the skin |
| Data > Skinning | Bone Influences | 4 (the default); Include All Bone Influences off | the app reads four per vertex |
| Animation | Animation (the section's tick box) | **off** | the file is the resting dog; poses are the app's |

Press Export. The file is in millimetres (Blender units); leave it so, packaging scales it (Traps, Units).
The K9 panel calls the exporter with exactly these settings, so both ways give the same file.

### C4. Put things back

Delete `<Breed>_export`. Move `<Breed>_body` back into the breed's collection (M), delete the empty
`not exported` collection. On the dog, every shape key at 0. Do not save the file in
between if you are unsure: closing without saving puts everything back.

Then section B.

## Traps

- Every breed shares the master's layout (1,918 quads, the same vertex order). Moving vertices is free;
  adding or removing a loop makes a new topology: the fit keys, the own-part tags and every saved
  project's paint are then for another mesh. Rebuild with `blender/make_dog.py -- "<Breed>" --force`.
- Never remove the Multires modifier with a script's `modifiers.remove()`: the detail stays in the mesh.
- Units are millimetres (DECISIONS D-UNITS-1): Scene > Units: Metric, Unit Scale 0.001, Length Millimeters, so
  1 Blender unit is 1 mm and every dog is at true size (a French Bulldog about 389 units tall). The glTF
  exporter writes Blender units as they are, so `detail.glb` is in mm; `npm run package:breed` sees a rest height
  over 10 and scales it by 0.001 (a metre file is taken as it is). Do not change the unit scale or apply a scale
  to the dog. The dog faces -Y and stands on Z = 0.
- A dog whose surface is not closed (a hole, an inner face) is refused by Check. Edit Mode > Select >
  Select All by Trait > Non Manifold shows where.
