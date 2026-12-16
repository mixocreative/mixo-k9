# subdiv: Blender's Subdivision Surface in pure TypeScript (not wired into the app)

Answers "can the Subdivision modifier be reproduced in the app, so the model is low poly before export".
Pure module, no Babylon, no DOM. Verified against Blender 5.2 (parity test below).

| File | Job |
| --- | --- |
| `sparseMap.ts` | A linear map child = weights over parents (CSR); `applyMap` for any per-vertex channel, `composeMaps` for levels |
| `cage.ts` | `Cage` type, edge/vertex adjacency, Blender crease (0..1) to OpenSubdiv sharpness (`crease^2 * 10`) |
| `subdivide.ts` | `subdivideOnce` (Catmull-Clark, OpenSubdiv rules, semi-sharp creases) and `subdivide(cage, levels)` |
| `exportParity.py` | Blender script that regenerates `fixtures/parity.json` |
| `subdivide.test.ts` | Parity with Blender, plus the known unit-cube values and weight-sum = 1 |

## What it does
- Child vertex order per step: `[parent vertices][one per edge][one per face]`; faces come out as quads.
- Creases: Blender edge crease `c` becomes sharpness `10 c^2`; each level loses 1 and the edge splits in two; edge point
  slides to the midpoint by `min(sharpness, 1)`; vertex rules smooth / crease / corner by sharp-edge count, blended when a
  semi-sharp edge fades out (two fading edges average).
- Boundary edges are infinitely sharp; `keepCorners` (default, Blender "Keep Corners") holds a one-face boundary vertex.
  `keepCorners: false` is Blender's "All".
- Every row of the map sums to 1, so colours and skin weights stay normalised under the same map.

## Parity (Blender 5.2.0 LTS, `Use Limit Surface` OFF, creases ON, 1e-5 relative)
9 cages x level 1 and 2, all matching: plain cube, one edge 0.3 and 1.0, a ring 0.2 and 1.0, an asymmetric chain, a
prism with triangles, an open grid with creases (Keep Corners and All). Blender numbers level 2 differently, so the test
matches vertices one-to-one by position. Not covered: a real head cage. The shipped breed GLBs are triangulated (no quad
cage in the package), so `readBreedMesh` cannot give one; the cage must come from the cut head's quads.

## Not done (known gaps)
- **Use Limit Surface** (Blender's default ON): vertices sit on the limit surface, so output differs from the plain
  points (fixtures hold both: `levelN` OFF, `limitN` ON). Needs the limit stencil (smooth `(n^2 v + 4 sum e + sum f) / (n (n+5))`,
  crease `(4 v + a + b) / 6`) applied to the last level; fractional creases there are OpenSubdiv patch behaviour, unverified.
- Vertex creases, non-uniform (Chaikin) creasing, non-manifold edges (throws), face-varying UVs.

## What wiring needs (do not do it before the owner decides)
1. **Ship the cage**: the package keeps the quad cage (faces as n-gons, not triangles) and per-edge creases; the
   `meshData` contract carries `faces` and `creases` next to `indices`.
2. **Multires detail as offsets**: Multires sculpt detail is a displacement over the Subdivision result at each level. Ship it
   as offsets per child vertex (level N), added after `applyMap`; the child vertex order here is the offset order, so the
   exporter must write offsets in this order, not Blender's.
3. **Skin weights**: run `applyMap` on the 4 weights per joint column (a dense joints-by-vertices weight matrix, not the
   4-slot glTF layout), then keep the 4 largest per vertex and renormalise to sum 1 before skinning. Colours go through the
   same map directly; morph deltas too (linear).
4. **Export level**: pick the level at export (the preview LOD one level lower); `subdivide(cage, levels).map` is the whole
   chain in one map, so it is computed once per breed and applied per channel.
5. Triangles for the GLB: each quad splits along a fixed diagonal; do it after the map so every channel keeps its index.
