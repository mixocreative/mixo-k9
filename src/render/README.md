# src/render/ - the Babylon side: the 3D viewport

Start here: `renderScene.ts` (`startViewport(canvas)`: the one way in), then `frameCamera.ts` (the numbers).

| File | Job |
| --- | --- |
| ViewportCanvas.tsx | the canvas and the one line of words over it; starts the scene and the dog sync; measures how much of the view the phone's sheet covers. React, like PhotoOverlay.tsx; nothing else here is |
| renderScene.ts | runs the viewport on a canvas: engine, scene, resize, pixel ratio, the current dog, dispose |
| buildStudio.ts | the lights and the contact shadow; clears to transparent so the page's backdrop shows |
| createOrbitCamera.ts | the orbit camera and its pointer rules (spec §04A); `zoomAt` closes on a place on the dog, for the brush |
| frameCamera.ts | pure: framing distance, zoom and pan limits, zoom at a point, the pixel-ratio cap. Unit-tested |
| loadBreedGlb.ts | loads a GLB (URL or bytes) at real size; hands back the joints and morph targets by name, the body, the bounds; zeroes every morph weight |
| driveDog.ts | puts an evaluated dog on the loaded one: morph weights, joint rotations and places (on a fitted dog the places are not the joints: `engine/fit/fitJoints.ts` `placeViewportBones`), the floor lift; paints the vertex colours; `cutBody` swaps the body's triangles when a part hides its own ear or tail |
| showParts.ts | draws the swapped ear and tail parts, already posed by the engine, as one plain mesh in the coat's material, coloured per vertex |
| syncDog.ts | hears the breed and project stores and keeps the scene's shape the same as the project: which mesh is on show (preview, then detail), fit, pose, parts |
| syncCoat.ts | keeps the dog's colours the same as the project's coat (base, pattern, paint), and is the brush while the Paint mode is on: a press on the dog becomes dabs on the paint layer. Reads stores, like syncDog |
| pointerTool.ts | hands the pointer to a tool (the brush): a press on the dog goes to the tool, beside it or with two fingers to the view; zoom at the pointer |
| PhotoOverlay.tsx | React: draws the owner's photo of their dog over the view where the project places it, and takes the press that picks a colour or a neutral spot from it. Redrawn after every frame, from `Viewport.getView()` |
| syncPose.ts | the posing tool while Rotate joints or Drag paws is on (DECISIONS D-POSE-1): works out where the handles are from the posed skeleton, takes a press on one, and turns the drag into a hand edit of the pose through `editPose.ts`. Reads stores, like syncDog |
| PoseOverlay.tsx | React: draws the handles and bones over the view on a 2D canvas after every frame, and writes where they are to `data-handles` for the walk |
| roleColors.ts | reads a palette role (CSS variable) for the scene; the only door for a colour |
| probeWebgl.ts | `?probe=webgl`: one Babylon frame, for the walk and for a person on a new device |

**How it hangs together.** `Shell.tsx` draws `<ViewportCanvas />` inside `main.viewport`, which stays the same
element for every stage, so the scene is made once and a move never rebuilds it. `ViewportCanvas` imports
`renderScene.ts` dynamically (its own chunk, after the first paint) and calls `startViewport(canvas)`, which
returns a `Viewport`: `loadBreedGlb(source)`, `driveDog(drive)`, `paintDog(rgb)`, `cutBody(indices)`,
`showParts(shape, rgb)`, `setCoveredBottom(share)`,
`frameDog()`, `dispose()`.

**Who poses the dog.** Not Babylon. `syncDog.ts` calls the engine's `resolveDogState` (the function the export
worker also calls) on the mesh on show, and `driveDog` copies its answer onto the loaded GLB: a weight per morph
target, a rotation per joint, one lift for the root. Babylon then skins on the GPU. Swapped ear and tail parts are the exception: the engine poses them on the CPU
(`src/engine/parts/`, a part turns about its own joints, not the breed's) and `showParts` only draws the result. The numbers on screen and
in the file come from one place (R17); nothing in this folder decides a pose.

**Pointer rules** (spec §04A): one finger or a left drag orbits; a pinch or the wheel zooms; two fingers pan.
The right and middle buttons do nothing (the spec's trap line: Babylon's default right-drag pan is off), so a
mouse cannot pan; the view keys of §04A will give it a way. Ctrl + drag panning is off too.

Traps:
- Never import Babylon statically from `ViewportCanvas.tsx` or anything `Shell.tsx` imports: the engine would
  land in the first load. Stage code never imports Babylon at all (the import-scan guard).
- `scene.useRightHandedSystem = true` comes before any load (spec §03), or the loader mirrors `__root__`.
- The canvas is `position: absolute` (shell.css). As a grid item it sizes its cell from its own pixel buffer
  and grows without end.
- No colour is written here: the colour-literals guard scans this folder. Backdrop = the page's CSS; scene marks
  = `readRole()`.
- The scene draws on demand (`renderScene.ts`): `wake()` after a drag or a zoom, for `DRAW_AFTER_CHANGE_MS`
  (the camera glides on); `show()` after a resize or a change of the dog, for the much shorter
  `DRAW_AFTER_SET_MS` (nothing moves after it; the long one cost the phone layout 1.5 s of detail-mesh frames
  on every step change). A new thing that changes the picture and calls neither shows up
  only at the next drag. A still canvas also has an empty WebGL buffer: copy it only in a frame that drew.
- `LoadedBreed.boundsM` is the rest shape's box. Babylon does not refresh bounds for a pose or a morph.
- A GLB from the Blender exporter says every morph target starts at weight 1 (all shape keys on at once: a
  swollen dog). `loadBreedGlb` sets them all to 0. Never trust the file's default weights.
- The loader mirrors nothing because of the right-handed scene, so a joint's `rotationQuaternion` takes the
  engine's quaternion as it is. Change handedness and every pose flips.
- `syncDog` drops a breed load that finishes after a newer one started; without that check a slow first load
  can land on top of the breed the person switched to.
- Nothing scales or centres the dog (spec §03A). The camera frames it.

Debt, written down:
- The contact shadow is a soft disc sized to the rest footprint, not a cast shadow: it does not follow a pose.
  Next: a shadow map, with the first pose that moves the body off its footprint enough to look wrong.
- The camera frames the rest box, so a pose that reaches outside it (Play bow's tail) can leave the frame.
  Next: frame the posed box that `resolveDogState` can already measure.
- Every fit or pose change re-evaluates the whole preview mesh on the page's thread (tens of milliseconds for
  the draft Labrador). Next: evaluate once per animation frame, if a slider drag stutters on a phone.
- The `renderScene` chunk is about 1.6 MB (380 kB gzipped): `@babylonjs/loaders/glTF/2.0` brings every glTF
  extension. Next: import only the extensions breed packages use, once Gate A fixes that list.
- The canvas has no focus ring (shell.css says why). Next: the view keys of §04A.
- A lost WebGL context is not handled; Babylon restores it by itself where the browser allows.

**Which mesh is on show.** The preview LOD first (a third of the bytes), then the detail mesh as soon as
`breedStore` has it, swapped in without moving the camera. The coat's pattern and paint are per vertex of the
detail mesh, and the export makes its file from that same mesh, so a painted vertex on screen is the vertex in
the file. Until the detail mesh arrives the dog wears its base colour only and cannot be painted.

**One active tool** (`pointerTool.ts`). The viewport has ONE owner of the pointer at a time, set with
`Viewport.setPointerTool(tool | null)`: null is Look (Babylon's own orbit), the brush is Paint, and any other
tool that acts on the dog (Pose: joint handles, a paw drag) is a third `PointerTool`, not a second set of
pointer listeners on the canvas. A tool gets rays, not events: `begin` returns true if the press landed on
something of its own (then `move` and `end` are its), false to let the press turn the view; `cancel` when a
second finger turns the press into a two-finger orbit; `probe` says where a zoom should close. Whoever owns
the mode sets it and clears it: `syncCoat.ts` `giveBrush` does that for `colour.paint`, from the stage and
`paintStore.look`; `syncPose.ts` `giveTool` does it for `pose.rotate` and `pose.drag`. Trap: two callers setting tools would take the pointer from each other; a new mode needs
its own stage (or mode) id so only one of them is ever active.

**The brush** (`syncCoat.ts`, DECISIONS D-COLOUR-2). The ray under the pointer is Babylon's; everything after is
the engine's, on the engine's own posed positions: `castRay` finds the triangle, the hit is carried to the REST
mesh by its barycentric weights, `collectDab` walks the surface from there (never through the air to a nearby
leg), `applyDab` writes the paint, `layPaint` recomposes only the vertices touched. So paint is stored at rest
and follows any fit, pose or part. A stroke is committed to the project when the pointer lifts.
- Trap: the brush hits the triangles that are DRAWN. With a swapped ear the breed's own ear is cut away and
  cannot be painted; the swapped part itself cannot be painted yet either (it takes the body's colour nearest it).
- Trap: `paintDog(rgb, vertices)` copies only those vertices on the CPU but uploads the whole colour buffer.
  Measure before adding dirty ranges: it is one `bufferSubData` of a few hundred kilobytes.

**The posing tool** (`syncPose.ts`, DECISIONS D-POSE-1). Nothing of it is in the 3D scene: `syncDog` hands it
every evaluated dog (`setPosed`), it reads the joints' places from the engine's `worldMatrices` and measures
every drag on that state's `skeleton` (the FITTED one, DECISIONS D-FIT-JOINTS: never `mesh.skeleton`, which is
the default dog's), and `PoseOverlay.tsx` projects them with `Viewport.getView()` onto a 2D canvas. A press picks the nearest handle
in SCREEN pixels (26 under a finger, 16 under a mouse), so the dot is not the touch target; a press beside
every handle returns false from `begin` and turns the view. A drag calls the engine (`rotateJoint`,
`dragTarget`, `moveBody`) from the pose the drag STARTED on, with the whole movement so far, and shows it with
`previewPose` (no Undo step); `end` commits one step, `cancel` (a second finger) puts the starting pose back.
Traps: the overlay redraws on the scene's frames, and the scene only draws when woken, so anything that moves
a handle must end in `show()` (a pose change does, through `driveDog`); and from the side the two paws of a
pair lie on one another and depth does not decide which is taken: the person turns the view a little to
reach the far one.
