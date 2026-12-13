# src/engine/export/ - from an evaluated mesh to a checked print file

Pure code: no React, no Babylon, no DOM. Spec §03A (scale), §07 (pipeline, label), BUILD-PLAN Gate A (P0).
Start here: `validateGeometry.ts`, then `decideExportLabel.ts`.

The order the export worker (Gate B) will call them in:
`resolvePrintScale` → `scaleToPrintMm` → `writeStl` or `writeThreeMf` → `readStl` → `validateGeometry` → `decideExportLabel`.

| File | Job |
| --- | --- |
| `triangleMesh.ts` | the mesh shape every step passes on (`positions`, `indices`), its bounds, three vector helpers |
| `scale.ts` | `resolvePrintScale`: ratio 1:N or a target height, length or width on the posed body; `scaleToPrintMm`: metres to the millimetre export copy |
| `testMeshes.ts` | boxes for the tests, and the Gate A P0 cube at print size; imported only by tests |
| `validateGeometry.ts` | measures a mesh against the solid checks (finite, degenerate, holes, edges, winding, volume, parts, self-intersection); profile warnings are a stub until coupons set minimums |
| `countSelfIntersections.ts` | counts triangle pairs that cut through each other; touching does not count |
| `decideExportLabel.ts` | Printable or Failed from that report, with the failing `SOLID-*` codes; the only place a label is assigned |
| `writeStl.ts` | binary STL, millimetres |
| `readStl.ts` | reads a binary STL back and welds corners by exact position, for the re-import check |
| `writeStoredZip.ts` | a zip with no compression, so 3MF needs no dependency |
| `writeThreeMf.ts` | 3MF: one object in millimetres plus the two package files |
| `checkManifoldStatus.ts` | asks manifold-3d whether it accepts the mesh; async, a second opinion and the union preflight, never the label |

Units: metres until `scaleToPrintMm`, millimetres after. Parameter names say which (`meshM`, `meshMm`).
Every tolerance is in `../limits.ts`.
