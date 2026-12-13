# blender/poses/ - the body poses, written as a table and checked on a real dog

| File | What it is |
| --- | --- |
| `pose_table.py` | **The poses.** One entry per pose: id, names (en, zh-Hant, ja), each bone's turn in degrees, the sliders it starts with, and what it rests on. Plain data, no Blender. Start here. |
| `make_poses.py` | Poses the live breed of `breeds/breeds.json` as the table says, measures what touches the floor and whether the dog stands, renders it, and writes `catalogue/poses/<id>/<version>.json` and its thumbnail. |
| `poses.report.json` | What the last `--write` measured for each pose: the bones on the floor, how far the centre of mass is inside the contact outline. |
| `renders/` | `<id>_side.jpg` and `<id>_34.jpg` for every pose. Look at them after any change. |

```sh
B='"C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python blender/poses/make_poses.py --'
$B                        # measure every pose, print the table, write nothing (about 15 s)
$B --only walk --renders  # one pose, with pictures
$B --renders --write      # everything: renders, catalogue items, thumbnails, the report (about 3 min)
```

Renders are EEVEE; nothing here needs the GPU for compute.

## Adding or changing a pose

1. Add or edit its entry in `pose_table.py` (the top of that file says how a turn is written).
2. Run with `--only <id> --renders` and look at both pictures. A paw that should be down and is not shows in
   the table line as `missing`; `gapMm` says how far each part is above the floor.
3. Run `--renders --write`, then `npm test` and `npm run test:slow`.
4. A pose that is already released and must change gets `version=2` in the table: version 1 stays in its
   file for the projects that reference it and is marked `retired`.

## What "rests on the floor" means here

The app puts the posed dog's lowest vertex on the floor (`src/engine/resolveDogState.ts`). So a pose is only
good for printing if everything meant to touch is at that same height. `make_poses.py` checks it: skin within
4 mm of the lowest point counts as touching (0.5 mm on a 100 mm print), and a pose whose `touches` are not
found is not written. `freeStanding` is true when the centre of mass is at least 10 mm inside the outline of
the touching points.

Traps:
- **Measured on one dog at the default fit.** The turns are breed-independent; which point ends up lowest is
  not. A fit slider moves the skin and leaves the joints where they were, so at a slider's end a paw can be a
  few millimetres off the floor. `npm run test:slow` checks those dogs still export Printable, not that every
  paw touches.
- **Sit, lie and play bow were redone as version 2** (2026-12-14). Version 1 was written for an earlier draft
  dog; on the current one its rump and elbows floated up to 18 cm above the floor.
- **The slider table is copied** from `src/engine/pose/rigControls.ts` into `make_poses.py`, so a preset
  renders here as the app shows it. The round trip catches a copy that drifted: `--dump <folder>`, then
  `K9_POSE_DUMP=<folder> npm run test:slow -- pose-roundtrip` compares every vertex with the app's
  (0.004 mm at worst when written).
- The contact values were found by solving a few joint angles until the listed parts met one floor; they are
  not round numbers on purpose. Changing one joint of a folded leg by hand lifts something else.
- `make_poses.py` imports the render studio from `../placeholder/make_placeholder_labrador.py`.

Not done: scratching an ear with a hind leg. It needs the spine curled and the hind paw at the head, which
this rig's skin does not hold without tearing; left out rather than shipped ugly.
