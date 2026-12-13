# Resolve report: rebuilding a folded dog as one solid

What the resolve of spec §07 "Posed self-intersection" costs and what it returns (DECISIONS D-SELF-2, which
closed O-SELF). Run on 2026-12-14 on the development desktop (Windows 11, Node 24.22.3, AMD Ryzen 9 9950X,
62 GB), on the draft Labrador `labrador-placeholder` revision `3d90529271eb` (103 366 triangles).
The code: `src/engine/export/resolveSelfIntersection.ts`, `voxeliseSolid.ts`; the budgets: `src/engine/limits.ts`.

**Not measured:** a phone, and a browser's own memory. Every number below is Node on the desktop. The phone
budget's rows are that budget run on the desktop, which says what the file is, not whether a phone can make it
(BUILD-PLAN P5). In the browser the same export runs in the worker; `npm run walk` exports a sitting dog in
headless Chromium and WebKit and is the only browser evidence: the whole test (load, pose, export, download)
took 34 to 47 s in Chromium and 45 to 66 s in WebKit over two runs, with four browsers and the stage walk
running at once.

## Sit, at two sizes

One export each in a fresh process: pose, scale, write, check, rebuild, write, check. Peak memory is the
process's peak resident size; it was 115 MB with the mesh loaded and nothing exported.

| Pose | Height | Budget (nodes) | Label | Time | Voxel | Triangles | STL | Peak memory |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| sit | 100 mm | desktop, 8 000 000 | Printable | 14.6 s | 0.40 mm | 443 992 | 22.2 MB | 784 MB |
| sit | 200 mm | desktop, 8 000 000 | Printable | 16.0 s | 0.80 mm | 443 992 | 22.2 MB | 783 MB |
| sit | 100 mm | phone, 2 000 000 | Printable | 4.8 s | 0.65 mm | 170 796 | 8.5 MB | 361 MB |
| sit | 200 mm | phone, 2 000 000 | Printable | 5.8 s | 1.30 mm | 170 796 | 8.5 MB | 362 MB |
| stand | 100 mm | either | Printable | 0.8 s | none: exact | 103 366 | 5.2 MB | 166 MB |

**The size of the print does not change the cost.** The voxel is the finest grid the budget allows over the
dog's bounds, so it is a share of the dog (about 1/270 of the longest side on the desktop budget, 1/170 on the
phone's): twice the dog is twice the voxel, the same grid, the same triangles, the same time. A larger print
is not a finer one. To put more detail into a large print the budget has to rise, and memory with it.

Where the 14.6 s goes, roughly: 1 s to find the dog needs it (the first check counts thousands of crossing
pairs), 1 s to sample the grid, 6 to 7 s in Manifold's `levelSet` (it asks for the field at about two points a
node, each a call from WASM into JavaScript), and 5 s to check the rebuilt file (444 000 triangles through
`countSelfIntersections`' one-axis sweep). The last is the cheapest to cut: a grid or BVH in that sweep.

## Every pose, every fit corner

`npm run test:slow` (`tests/slow/pose-export.slow.ts`), at the default 80 mm height. All 48 rows Printable.
The fit grid runs on the phone budget (the coarser, harder one); "one slider" is each of the four fit sliders
at −1 and at +1 with the rest in the middle, "all" is every slider at the same end.

| Pose | Fit | Budget | Label | Time | Voxel | Triangles |
| --- | --- | --- | --- | --- | --- | --- |
| stand | default | desktop | Printable | 1.2 s | exact | 103 366 |
| stand | default; leg, body, muzzle length ±1 | phone | Printable | 0.8 to 0.9 s | exact | 103 366 |
| stand | build −1 / +1 | phone | Printable | 4.9 / 4.6 s | 0.57 / 0.59 mm | 197 424 / 206 002 |
| stand | all −1 / all +1 | phone | Printable | 4.8 / 6.8 s | 0.58 mm | 199 548 / 206 138 |
| sit | default | desktop | Printable | 14.2 s | 0.32 mm | 443 994 |
| sit | default, 8 one-slider corners, 2 all-slider corners | phone | Printable | 4.3 to 7.6 s | 0.50 to 0.54 mm | 168 514 to 182 100 |
| lie | default | desktop | Printable | 16.7 s | 0.50 mm | 563 566 |
| lie | default, 8 one-slider corners, 2 all-slider corners | phone | Printable | 5.2 to 6.5 s | 0.78 to 0.82 mm | 213 586 to 230 112 |
| play-bow | default | desktop | Printable | 15.3 s | 0.33 mm | 542 510 |
| play-bow | default, 8 one-slider corners, 2 all-slider corners | phone | Printable | 4.5 to 6.4 s | 0.52 to 0.55 mm | 197 394 to 222 600 |

Times here are from a run with other work on the machine, so they are a little above the table before.
Lie down has the largest voxel because the lying dog is the longest for its height.

## What was tried and thrown away

- **Counting crossings by parity** hollows the overlap: the unit test `voxeliseSolid.test.ts` fails on it.
- **Welding short edges with a tolerance of 0.01 voxel or more** (Manifold `simplify`) cut the triangle count
  from 444 000 to 286 000, and to 116 000 at 0.05, and each time pushed one sheet through another where two
  were close: 4 and 46 self-intersecting pairs. `RESOLVE_WELD_VOXELS` stays at 0.001, which only removes
  zero-length edges. The triangle count is the price.
- **Filling air pockets on the grid** (a flood from outside) missed the pockets the surface seals between
  nodes. They are dropped as shells of negative volume instead, after the surface exists.
- **Keeping every loose piece** failed the part count: a wall or neck thinner than a voxel breaks into crumbs
  (on sit, up to 12 mm³ against a 69 700 mm³ dog). Pieces under `RESOLVE_CRUMB_FRACTION` are dropped.
- **Counting a crossing total above zero instead of not zero** also passes all 48 rows. It differs only where
  the folded skin encloses a pocket inside out (about 0.07 % of the sitting dog's volume): "above zero" leaves
  those out, "not zero" prints them solid. "Not zero" is what ships; this is the first thing to try if a print
  shows a lump in a crease.

## What it loses

- Detail finer than the voxel, over the whole body, not only at the fold. Not judged by eye or on a print yet.
- The height can come out under the target by part of a voxel where the top is thin: lie measured 99.64 mm
  for 100 mm on the desktop budget and 99.36 mm on the phone's, past `boundsTolMm`. The scale is not fixed
  again after the rebuild.
- The original vertices, so UVs and vertex colour: a rebuilt full-colour export is shape only.
