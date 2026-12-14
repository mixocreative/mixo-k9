# src/engine/export/ - from an evaluated mesh to a checked print file

Pure code: no React, no Babylon, no DOM. Spec §03A (scale), §07 (pipeline, label), BUILD-PLAN Gate A (P0).
Start here: `runExportPipeline.ts` (the order of the steps), then `validateGeometry.ts` and `decideExportLabel.ts`.

The order `runExportPipeline` calls them in, after `resolveDogState` (`../`) has posed and fitted the mesh:
`resolvePrintScale` → `scaleToPrintMm` → `writeStl` → `readStl` → `validateGeometry` → (only if the dog passes
through itself: `resolveSelfIntersection` → `writeStl` → `readStl` → `validateGeometry`) → `decideExportLabel` →
`transferColours` if the profile is Full colour → `writeThreeMf` or `writeGlb` if 3MF or GLB was asked for.

With swapped ear or tail parts (`../parts/`, DECISIONS D-PARTS-2) the mesh that enters at `resolvePrintScale` is
the body with its own ear or tail cut off and capped, plus the posed parts, as separate closed surfaces. They
cross, so the checks always send such a dog to the rebuild, whose union makes it one solid. On a socket base
(D-PARTS-3, base v2) a part with an open root ring is seated instead: its ring copies the body's and the STL's weld
by position closes the seam, so only the allowed overlaps (eyeballs, tongue: `allowedShells.ts`) need the union. The scale is still
measured on the body alone. A rebuild that fails its own check is tried again on a coarser grid
with the field cleared (`RESOLVE_ATTEMPTS`, `RESOLVE_CLEAR_VOXELS` in `../limits.ts`; the trap is told in
`resolveSelfIntersection.ts`) before the file is Failed.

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
| `allowedShells.ts` | `SEPARATE_SHELLS`: the closed shells a dog may carry apart from its body (eyeballs, tongue: D-BASE-2, D-FACE-1), each with its reason; `countAllowedShells` so a one-piece check expects 1 + that many |
| `countSelfIntersections.ts` | counts triangle pairs that cut through each other; touching does not count |
| `decideExportLabel.ts` | Printable or Failed from that report, with the failing `SOLID-*` codes; the only place a label is assigned |
| `writeStl.ts` | binary STL, millimetres |
| `readStl.ts` | reads a binary STL back and welds corners by exact position, for the re-import check |
| `writeStoredZip.ts` | a zip with no compression, so 3MF needs no dependency |
| `writeThreeMf.ts` | 3MF: one object in millimetres plus the two package files; with colours, a Materials extension colour group and a colour on every triangle corner |
| `writeGlb.ts` | GLB: the same mesh in metres, colours as `COLOR_0` (linear); the second full-colour format |
| `transferColour.ts` | carries the coat from the posed body onto the vertices that are written, by nearest point on the body's surface; this is how a rebuilt dog keeps its colour |
| `readThreeMf.ts` | reads back a 3MF this app wrote, colours included; for the tests and the browser walk only |
| `resolveSelfIntersection.ts` | the resolve of spec §07: a mesh that passes through itself becomes one solid, the union of what it encloses. Picks the voxel from the budget, runs Manifold's `levelSet` on the grid, drops sealed air pockets and crumbs, pulls apart sheets that touch at a point |
| `voxeliseSolid.ts` | the grid that step reads: signed distance to the surface at every node, positive inside the union (crossings counted along columns, never parity) |
| `loadManifold.ts` | loads the Manifold WASM once; the browser worker tells it where the file is served |
| `checkManifoldStatus.ts` | asks manifold-3d whether it accepts the mesh; async, a second opinion and the union preflight, never the label; tests only so far |

**Colour in the file** (DECISIONS D-COLOUR-2). Only the Full colour profile writes it, and only into 3MF or GLB;
STL is always the shape alone. The coat is composed by `../colour/composeCoat.ts`, the function the viewport
shows, on the detail mesh; `transferColours` then gives every vertex of the mesh that is written (the welded
re-import, or the rebuilt solid, whose vertices are all new) the colour of the nearest point on the posed body.
- 3MF: the 3MF Materials and Properties extension, `m:colorgroup` with sRGB `#RRGGBB` and `pid`/`p1`/`p2`/`p3`
  on each triangle, which is vertex colour in 3MF terms. Read as colour by full-colour tool chains that
  implement the extension (lib3mf-based ones; Mimaki's 3D Link lists 3MF). **Not** read as colour by the
  filament slicers (PrusaSlicer, Bambu Studio, OrcaSlicer, Cura): they paint by their own per-triangle
  segmentation and open this file as the shape. Nobody has opened one of these files in a print service's
  software yet (O-MIMAKI is still open): that is the next check, not a thing this folder can prove.
- GLB: `COLOR_0`, for services and viewers that take glTF.
- Trap: the source is the WHOLE body, own ears and tail included, even when parts are swapped: a swapped part
  has no coat of its own, so it takes the body's colour nearest it.

Units: metres until `scaleToPrintMm`, millimetres after. Parameter names say which (`meshM`, `meshMm`).
Every tolerance is in `../limits.ts`.
