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

Units: metres until `scaleToPrintMm`, millimetres after. Parameter names say which (`meshM`, `meshMm`).
Every tolerance is in `../limits.ts`.
