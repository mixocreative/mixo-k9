# Brief: the K9 Blender panel (one pasted script)

Two builders (Fable, Astra) each make their own version from this same brief; the owner picks one.
Write ONLY inside your own folder: `blender/candidates/<you>/`. Do not edit anything else in the repo. Do not commit.

Read first: `ASSET-PIPELINE.md` (sections "Asset iteration workflow" and the input contract), `DECISIONS.md`
(D-BLEND-1, D-RIG-2, D-UNIT-1, D-BLENDER-1, D-LABEL-1), `TECHNICAL_SPECIFICATION.md` §03 (rig) and §05 (units).

## What to build

`blender/candidates/<you>/k9_panel.py` — ONE file, Blender 5.2 LTS, pure `bpy`/`bmesh`/stdlib, no installs.

How the owner uses it: opens Blender, pastes the whole file into the Text Editor, presses Run. A "K9" tab appears in
the 3D View sidebar (N panel). Running it again unregisters its own classes first and loads fresh (no errors, no
duplicates). Restarting Blender removes it (nothing installed, nothing written to preferences or startup). It changes
the scene ONLY when a button is pressed.

One .blend holds every dog: one collection per breed (e.g. `Labrador`), each with its own mesh and its own copy of a
hidden master armature `K9_RIG_MASTER`.

Buttons:
1. **Create master rig** — builds `K9_RIG_MASTER` in a `K9_MASTER` collection from a bone table in the script: the
   FULL canine rig (D-RIG-2): spine/neck/head, both front and hind legs down to paws, tail chain, ear chains, jaw,
   tongue chain, eyes, eyelids. Semantic names, `.L`/`.R` suffixes, a parent for every bone, sized for a medium dog
   in metres (Labrador-ish, ~0.57 m at the withers), +Y forward or the glTF-friendly convention you justify in a
   comment. Refuses (with a message) if it already exists.
2. **New dog from master** — asks a breed name; creates collection `<Breed>` with a copy of the master armature
   named `<Breed>_rig`. Never links the copy to the master's data (each dog owns its bones' positions).
3. **Check** — for the active dog collection, lists every problem in plain words in the panel and selects the faulty
   object: rig copy missing; bone missing/extra/renamed vs master; parent differs; mesh missing; mesh not parented /
   no Armature modifier to its rig; scene units not metric scale 1.0; mesh not watertight-manifold (boundary edges,
   non-manifold edges); unapplied object scale. Each problem has a code, a sentence, and the fix.
4. **Sync from master** — adds bones that exist in the master but not in the dog's copy (placed relative to their
   master parent), never moves or deletes existing bones. Reports what it added.
5. **Export selected / Export all** — exports each dog collection (mesh + its rig) to `<out>/<breed>/detail.glb`
   (glTF binary, +Y up per glTF, apply modifiers OFF, skinning ON, morph targets ON). Export refuses a dog that fails
   Check (except warnings). Export all first saves a dated backup copy of the .blend next to it (if the file is saved).
   Output folder is a panel field, default `//k9_out` (relative to the .blend).

Headless use must run the same code: `blender -b dogs.blend --python k9_panel.py -- --export-all --out <dir>` and
`-- --check <Breed>` print a JSON report and exit non-zero on failure. Also add `-- --selftest`: in a fresh factory
scene it creates the master, makes a dog, adds a simple closed test mesh skinned to the rig, runs Check, exports, and
re-imports the GLB to confirm bone names survived; prints PASS/FAIL.

## Quality bar (owner's rules)
- Readable for a non-expert: the top of the file says in plain words how to use it. Comments say WHY and name traps.
- The bone table is data at the top, one line per bone (name, parent, head, tail), so the owner can read/edit it.
- Re-run safety: unregister by stored class list; handle "already registered".
- No hidden side effects: no handlers, no timers, no preference writes, no auto-run.
- Test it yourself with Blender 5.2 headless:
  `"C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python k9_panel.py -- --selftest`
  and also run the script twice in one session to prove re-run is clean.

## Report back
File path, line count, the exact selftest command and its output, the bone count and bone list summary, every
assumption you made, and anything not done.
