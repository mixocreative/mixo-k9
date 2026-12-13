# Astra candidate report

Delivered: `S:/ai/k9/blender/candidates/astra/k9_panel.py` — 540 lines.
Single pasted script, bpy/bmesh/stdlib only. No installation, handlers, timers, preference writes or startup edits. No commits or pushes.

## Exact selftest command

Run from `S:/ai/k9` in PowerShell:

```powershell
& 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe' -b --factory-startup --python blender/candidates/astra/k9_panel.py -- --selftest
```

Exit code: 0. Full captured output: `out/selftest.log`. Result line, verbatim:

```json
{"ok": true, "result": "PASS", "bones": 48, "path": "S:\\ai\\k9\\blender\\candidates\\astra\\out\\Selftest\\detail.glb", "checks": ["closed skinned mesh", "independent rig", "all bone names round-trip", "morph round-trip"]}
```

Tested Blender: 5.2.0 LTS, hash fbe6228777e7, built 2026-07-14 01:35:40.
Blender emitted an extension-cache warning under the restricted environment; export/import and tests succeeded. Non-factory CLI runs also warned that existing user preferences/startup were inaccessible. No preferences were changed by the script.

## Additional verification

`out/verify.py` runs the script twice in one session and confirms the original classes are unregistered, new classes are registered, and loading the script leaves objects, collections and scene units unchanged. It also tests missing-bone detection, sync relative to a refitted parent, preservation of every existing bone's rest head/tail, seven simultaneous fault categories, export refusal and a dated backup retaining the original blend filepath. Full output: `out/verify.log`.

`out/edge_tests.py` confirms an exported GLB contains exactly one scene, one mesh and one skin despite another dog and unrelated selected objects; it also tests open-mesh detection, missing rig, missing mesh and duplicate-master refusal. Passed with `--python-exit-code 1`.

Real CLI runs on `out/dogs.blend` passed `--check Selftest` and `--export-all --out S:/ai/k9/blender/candidates/astra/out/cli`. `--check Missing` printed a JSON FAIL report and exited 1 without needing `--python-exit-code`.

## Bone list summary: 48

- Body, 9: root, pelvis, spine.01–02, withers, neck.01–02, head, muzzle.
- Mouth, 4: jaw, tongue.01–03.
- Tail, 5: tail.01–05.
- Front legs, 10: shoulder, upper_arm, forearm, wrist, front_paw, each .L/.R.
- Hind legs, 8: thigh, shin, hock, hind_paw, each .L/.R.
- Ears, 6: ear.01–03, each .L/.R.
- Eyes, 2: eye.L/.R.
- Eyelids, 4: eyelid_upper and eyelid_lower, each .L/.R.

Every non-root bone has an explicit parent. The full editable table is near the top of the script, one row per bone.

## Assumptions and behavior choices

1. O-RIG remains open; this is an anatomically approximate medium-dog starter covering all requested bone families, not an approved or frozen rig-1.0.0 schema. Withers are 0.57 m high. Root alone has no parent.
2. Blender coordinates are +Z up, +Y forward, +X anatomical left. The bundled exporter converts to glTF +Y up, forward -Z, without an extra scale conversion.
3. The brief's units reference is outdated: current units are in specification §03A; §05 is Face & textures. Both relevant contracts were read.
4. Create master explicitly sets Metric, scale 1.0 and millimetre display. Merely running the script changes none of these. Incorrect length display alone is a warning; wrong metric system/scale blocks export.
5. Dogs are collections created by New dog from master, identified with a persistent collection marker. Arbitrary existing collections are not automatically treated as dogs. Collection names become output directory names; unsafe Windows names and names longer than 48 UTF-8 bytes are refused.
6. A dog's collection, including nested collections, contains export meshes and exactly one independent rig. Source sculpts and unrelated meshes must be outside that collection. Export selected means the active dog's collection, not an arbitrary subset of selected objects.
7. Check examines base mesh topology because export applies modifiers OFF. Meshes must be directly parented to their rig and have exactly one enabled Armature modifier targeting it. It additionally rejects vertices without positive deform-bone weights and shared armature data.
8. Sync preserves master-parent-local rotation and translation using the fitted dog's parent frame; it retains master bone lengths for additions. It does not proportionally scale additions by fitted parent length, reconnect existing bones, repair wrong parents or infer renamed bones.
9. Export includes all bones, skinning and morphs; animations are off. A temporary linked scene isolates export, then is removed. Existing meshes, weights, shape keys and rig data are not modified by export.
10. Relative output paths require a saved blend; an absolute folder works before saving. Export-all backs up current in-memory work to a microsecond-dated copy beside a saved blend; an unsaved blend has no backup. A failed dog does not prevent valid dogs from exporting when the failure is a Check issue.
11. Panel reports are last-check snapshots, clearly labeled; Check must be rerun after edits. This avoids automatic handlers/timers. Faults with an existing object select that object; absent objects and scene-wide problems may have no object to select.
12. The UI uses native Blender N-panel controls and the user's Blender theme. CSS/fonts from mixo-app-style cannot style bpy UI; no web assets or theme/preferences changes were added to this one-file deliverable. Labels are English as requested in the brief.
13. Selftest deliberately resets to an empty factory scene and creates a closed cube fixture, not a production dog mesh. Its default outputs live beside this candidate in `out/`.

## Not done / limits

No interactive visual UI inspection was performed; registration, operators' shared functions, export/import and CLI behavior were tested headlessly. No production dog sculpt, anatomical approval, IK controls/constraints, teeth/mouth solids, weight-quality review, self-intersection/positive-volume/part-count certification or full breed-package pipeline is supplied. Those are outside the requested panel implementation; a successful Check is explicitly not a Printable certification.

Graphify initialization/watch/update was not run because it would write outside the candidate-only boundary. Token-economy status was probed using Blender's bundled Python: Ollama was unavailable because its cache was inaccessible, Codex CLI was absent, and no cheaper compatible platform worker was confirmed. No model delegation was used; Blender probes provided directly checked results.

All deliverables and test output are under `blender/candidates/astra/`.
