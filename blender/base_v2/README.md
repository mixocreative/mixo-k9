# blender/base_v2/

Base mesh v2: the one modular dog every breed is fitted from (`research/base-mesh-v2-plan.md`; DECISIONS
D-BASE-2, D-SOCKET-1). It replaces the Labrador-derived master (`placeholder/make_labrador_cage.py`,
D-MODEL-1) at the pipeline switch (plan step 4); until then the old master is untouched and still builds the
shipped dogs.

| File | What it is |
| --- | --- |
| `spec.json` | The fixed numbers: socket rings, the quad budget, the morph budget, the skeleton minimums. Read by the two scripts and by `tests/guards/base-v2.mjs`. |
| `cage_v2.py` | **The mesh, numpy only.** `build_cage()` returns vertices, quads, pieces, vertex groups and sockets; also the socket and budget rules and the muzzle shape. `python blender/base_v2/cage_v2.py` is its selftest (closed, all quads, outward, exactly symmetric, sockets, budget, each rule shown failing once). |
| `make_base_v2.py` | **Blender side.** Builds the base into a mm scene with the K9 rig, fits the cage so its Subdivision meets the designed shape, adds the 30 fit keys, measures (crossings at rest and every key end, symmetry, sockets, budget) and writes `base_v2.summary.json`. `B --python blender/base_v2/make_base_v2.py -- [--out DIR] [--renders]` (B = Blender 5.2 `-b --factory-startup`). The .blend goes to `.tmp/dogbuild/v2/base_v2.blend` (a build product, not committed). |
| `review_sheet.py` | The owner's sheet from the renders and the summary: `python blender/base_v2/review_sheet.py --step 1a` writes `.tmp/dogbuild/v2-step1a_{1,2}.jpg`. |
| `base_v2.summary.json` | What the last build measured, and the geometry the guard re-checks (socket rings, bone ends). Generated; never edit it. |

## Step 1a: what is built

A trunk tube of 24-vertex rings (31 stations, rump to nose) closed by a 6x6 grid at each end; four legs out
of 4x2-face holes, with paws and four toes; ONE head on the same tube with a stand-in face (no eyes, mouth or
nose pad: step 1b cuts those in). 1,400 quads, 1,402 vertices, mm, true size (a 0.57 m Labrador), nose to -Y.

The head carries the rows only some breeds use; a lean breed leaves them flat. Each is a vertex group so a
later step can find it without vertex numbers:
- `loops.flews`: two rows just above the lip line along the muzzle (5 and 12 mm above it), for flews and jowls;
- `loops.nose-roll`: two stations close together just ahead of the stop, for the Pug / Bulldog fold;
- `loops.dewlap`: two extra stations in the throat, for the dewlap.

## Sockets (D-SOCKET-1)

| Socket | Ring | Patch | Start vertex | Winding |
| --- | --- | --- | --- | --- |
| `ear.L` | 12 | 4 faces down the skull side x 2 along it, stations 18-20, ring lines 2-6 | the front-top corner; then down the front edge | counter-clockwise seen from outside |
| `ear.R` | 12 | the mirror | vertex i is the mirror of `ear.L`'s vertex i | (so clockwise from outside: a mirrored part fits it) |
| `tail` | 8 | 2x2 at the top middle of the rump grid | the top midline vertex; then toward +X | counter-clockwise seen from outside (behind) |

- The ring's vertices are the vertex group `socket.<name>`; their order is the INT point attribute
  `k9_socket_slot` (1 = start vertex). Trap: not group weights: the tail ring lies on the midline and its turn
  reverses in the mirror, so ordered weights could never pass the symmetry check.
- With no part on, the socket is closed by its own patch faces (`k9_piece` = socket-caps): no hole, no fan.
  A part replaces its patch. The patches' inner vertices (3 per ear, 1 for the tail) come LAST in the vertex
  order, so the body's vertex numbers do not depend on whether a patch is there (D-PARTS-3, step 3).
- A part steps down from 12 to its 8-vertex flap rings (D-EAR-1) inside the part, never on the head.
- The ring sizes never change. The guard fails on any count, winding or start-vertex difference.

## Quad budget

About 61k triangles after subdivision: 1,918 cage quads x 16 x 2 at Multires level 2. Every piece has a row in
`spec.json` (`k9_piece` counts on the built mesh); the guard fails a piece over its row or rows over the total.

| Piece | Quads (max) | Built in | Built now |
| --- | ---: | --- | ---: |
| trunk (body, neck, dewlap rows, rump grid) | 440 | 1a | 432 |
| legs (4 legs, paws, 16 toes) | 670 | 1a | 664 |
| head (skull, muzzle, stand-in face, flews and nose-roll rows) | 290 | 1a | 284 |
| face (eyes, lids, socket walls, mouth, cavity, nose pad, nostrils; added to the head) | 260 | 1b | - |
| eyeballs (2 quad spheres of 24) | 48 | 1b | - |
| tongue (5 rings of 8) | 40 | 1b | - |
| ear parts (both) | 118 | 2 | - |
| tail part | 52 | 2 | - |
| **total with parts on** | **1,918** | | |
| socket caps (only with no part; replaced by the parts) | 20 | 1a | 20 |

## Multires and shape keys (settled in step 0)

- **Every key is authored on the cage (Basis), never on a Multires level.** The Multires detail is a
  displacement over the subdivided cage, so a cage key carries the detail with it.
- **The export bakes the evaluated surface once per key** (`k9_panel.baked_surface`, unchanged), because the
  glTF export does not apply modifiers: each morph target is the detailed surface at that key's end.
- **Expression keys (1b) are head-only and stored sparse.** A key may move only head vertices (1b's guard);
  Blender's glTF exporter writes shape keys as sparse accessors where that is smaller (`export_try_sparse_sk`,
  on by default), so a head-only key costs its moved vertices, not the whole dog. Fit keys stay dense.
- **Budget** (`spec.json` `morphs`): 30 fit keys + at most 12 expression keys, at most 44 morph targets, and
  `detail.glb` at most 10 MB for a mid-range phone. The guard checks the key count now; the GLB size is checked
  from step 3, when the base is first exported (until then no GLB exists to measure).

## Not in step 1a

Weights (1b, by part tag, not bone heat), eyes, mouth, nose pad, eyeballs, tongue, expression keys (1b);
ear and tail parts (2). Fit-key joint offsets are written to the summary (`jointOffsetsMm`) but not yet into
any package.

Debt: the shape tables are the Labrador's (`placeholder/labrador_anatomy.py`, metres, scaled by `cage_v2.MM`),
and the trunk/leg/cap helpers are ported from the old master; when it is retired the anatomy file stays.
