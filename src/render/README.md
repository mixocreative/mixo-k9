# src/render/ - the Babylon side: the 3D viewport

Start here: `renderScene.ts` (`startViewport(canvas)`: the one way in), then `frameCamera.ts` (the numbers).

| File | Job |
| --- | --- |
| ViewportCanvas.tsx | the canvas and the one line of words over it; starts the scene and the dog sync; measures how much of the view the phone's sheet covers. The only React file here |
| renderScene.ts | runs the viewport on a canvas: engine, scene, resize, pixel ratio, the current dog, dispose |
| buildStudio.ts | the lights and the contact shadow; clears to transparent so the page's backdrop shows |
| createOrbitCamera.ts | the orbit camera and its pointer rules (spec §04A) |
| frameCamera.ts | pure: framing distance, zoom and pan limits, the pixel-ratio cap. Unit-tested |
| loadBreedGlb.ts | loads a GLB (URL or bytes) at real size; hands back the joints and morph targets by name, the body, the bounds; zeroes every morph weight |
| driveDog.ts | puts an evaluated dog on the loaded one: morph weights, joint rotations, the floor lift; paints the vertex colours; `cutBody` swaps the body's triangles when a part hides its own ear or tail |
| showParts.ts | draws the swapped ear and tail parts, already posed by the engine, as one plain mesh in the coat's material |
| syncDog.ts | hears the breed and project stores and keeps the scene the same as the project; the only file here that reads a store |
| roleColors.ts | reads a palette role (CSS variable) for the scene; the only door for a colour |
| probeWebgl.ts | `?probe=webgl`: one Babylon frame, for the walk and for a person on a new device |

**How it hangs together.** `Shell.tsx` draws `<ViewportCanvas />` inside `main.viewport`, which stays the same
element for every stage, so the scene is made once and a move never rebuilds it. `ViewportCanvas` imports
`renderScene.ts` dynamically (its own chunk, after the first paint) and calls `startViewport(canvas)`, which
returns a `Viewport`: `loadBreedGlb(source)`, `driveDog(drive)`, `paintDog(rgb)`, `cutBody(indices)`,
`showParts(shape, rgb)`, `setCoveredBottom(share)`,
`frameDog()`, `dispose()`.

**Who poses the dog.** Not Babylon. `syncDog.ts` calls the engine's `resolveDogState` (the function the export
worker also calls) on the preview mesh, and `driveDog` copies its answer onto the loaded GLB: a weight per morph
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
- The scene draws on demand (`wake()` in `renderScene.ts`): after a drag, a zoom, a resize or a change of the
  dog, for `DRAW_AFTER_CHANGE_MS`. A new thing that changes the picture and does not call `wake()` shows up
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
