# src/engine/export/ - from an evaluated mesh to a checked print file

Pure code: no React, no Babylon, no DOM. Spec §03A (scale), §07 (pipeline, label), BUILD-PLAN Gate A (P0).
Start here: `runExportPipeline.ts` (the order of the steps), then `validateGeometry.ts` and `decideExportLabel.ts`.

The order `runExportPipeline` calls them in, after `resolveDogState` (`../`) has posed and fitted the mesh:
`resolvePrintScale` → `scaleToPrintMm` → `writeStl` → `readStl` → `validateGeometry` → (only if the dog passes
through itself: `resolveSelfIntersection` → `writeStl` → `readStl` → `validateGeometry`) → `decideExportLabel` →
`writeThreeMf` if 3MF was asked for.

With swapped ear or tail parts (`../parts/`, DECISIONS D-PARTS-2) the mesh that enters at `resolvePrintScale` is
the body with its own ear or tail cut off and capped, plus the posed parts, as separate closed surfaces. They
cross, so the checks always send such a dog to the rebuild, whose union makes it one solid. The scale is still
measured on the body alone. A rebuild that fails its own check is tried again on a coarser grid
(`RESOLVE_ATTEMPTS` in `../limits.ts`) before the file is Failed.

A dog that does not pass through itself is exported vertex for vertex. A folded one (sit, lie, play bow, a fit
slider at its end) is rebuilt as one solid on a voxel grid and loses detail finer than the voxel; the report
carries the voxel (`rebuiltVoxelMm`). Budgets and the tolerances of the rebuild: `../limits.ts`. What it costs:
`calibration/resolve-report.md`.

| File | Job |
| --- | --- |
| `runExportPipeline.ts` | one export from a mesh and a snapshot to file bytes and a report: pose and fit, scale, write, re-import, check, rebuild if folded, label. Async (the rebuild loads WASM). Called by `src/worker/exportWorker.ts` and by tests; no worker or DOM inside |
| `triangleMesh.ts` | the mesh shape every step passes on (`positions`, `indices`), its bounds, three vector helpers, `joinMeshes` |
| `scale.ts` | `resolvePrintScale`: ratio 1:N or a target height, length or width on the posed body; `scaleToPrintMm`: metres to the millimetre export copy |
| `testMeshes.ts` | boxes for the tests, a tube folded through itself (the "sitting" fixture), and the Gate A P0 cube at print size; imported only by tests |
| `validateGeometry.ts` | measures a mesh against the solid checks (finite, degenerate, holes, edges, winding, volume, parts, self-intersection); profile warnings are a stub until coupons set minimums |
| `countSelfIntersections.ts` | counts triangle pairs that cut through each other; touching does not count |
| `decideExportLabel.ts` | Printable or Failed from that report, with the failing `SOLID-*` codes; the only place a label is assigned |
| `writeStl.ts` | binary STL, millimetres |
| `readStl.ts` | reads a binary STL back and welds corners by exact position, for the re-import check |
| `writeStoredZip.ts` | a zip with no compression, so 3MF needs no dependency |
| `writeThreeMf.ts` | 3MF: one object in millimetres plus the two package files |
| `resolveSelfIntersection.ts` | the resolve of spec §07: a mesh that passes through itself becomes one solid, the union of what it encloses. Picks the voxel from the budget, runs Manifold's `levelSet` on the grid, drops sealed air pockets and crumbs, pulls apart sheets that touch at a point |
| `voxeliseSolid.ts` | the grid that step reads: signed distance to the surface at every node, positive inside the union (crossings counted along columns, never parity) |
| `loadManifold.ts` | loads the Manifold WASM once; the browser worker tells it where the file is served |
| `checkManifoldStatus.ts` | asks manifold-3d whether it accepts the mesh; async, a second opinion and the union preflight, never the label; tests only so far |

Units: metres until `scaleToPrintMm`, millimetres after. Parameter names say which (`meshM`, `meshMm`).
Every tolerance is in `../limits.ts`.
