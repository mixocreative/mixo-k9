# src/render/ - the Babylon side: the 3D viewport

Start here: `renderScene.ts` (`startViewport(canvas)`: the one way in), then `frameCamera.ts` (the numbers).

| File | Job |
| --- | --- |
| ViewportCanvas.tsx | the canvas and the one line of words over it; starts the scene. The only React file here |
| renderScene.ts | runs the viewport on a canvas: engine, scene, resize, pixel ratio, the current dog, dispose |
| buildStudio.ts | the lights and the contact shadow; clears to transparent so the page's backdrop shows |
| createOrbitCamera.ts | the orbit camera and its pointer rules (spec §04A) |
| frameCamera.ts | pure: framing distance, zoom and pan limits, the pixel-ratio cap. Unit-tested |
| loadBreedGlb.ts | loads a GLB at real size; hands back the skeleton, the morph target manager, the bounds |
| roleColors.ts | reads a palette role (CSS variable) for the scene; the only door for a colour |
| probeWebgl.ts | `?probe=webgl`: one Babylon frame, for the walk and for a person on a new device |

**How it hangs together.** `Shell.tsx` draws `<ViewportCanvas />` inside `main.viewport`, which stays the same
element for every stage, so the scene is made once and a move never rebuilds it. `ViewportCanvas` imports
`renderScene.ts` dynamically (its own chunk, after the first paint) and calls `startViewport(canvas)`, which
returns a `Viewport`: `loadBreedGlb(url)`, `frameDog()`, `dispose()`. `loadBreedGlb` resolves to a `LoadedBreed`
with `skeleton`, `morphTargetManager`, `body` and `boundsM`: what pose and fit will drive.

**The stand-in dog.** Until breed packages load (Gate B), `public/dev/test-dog.glb` is shown on the dev server
and with `?dev=1` on any build; without the flag a production page shows the placeholder words and an empty
studio. The file is a copy of the Blender selftest export (`blender/candidates/fable/out/selftest/selftest/detail.glb`:
a skinned box with one morph target, 50 joints, hovering above the floor), not a dog-shaped mesh.

**Pointer rules** (spec §04A): one finger or a left drag orbits; a pinch or the wheel zooms; two fingers or a
right drag pan. Ctrl + drag panning is off (nothing needs a held key). Assumption to settle: §04A's trap line
says to disable right-drag panning; the viewport task asked for it, and without it a mouse has no way to pan,
so it is on. It is one line in `createOrbitCamera.ts` (`attachControl`) to turn off if the owner says so.

Traps:
- Never import Babylon statically from `ViewportCanvas.tsx` or anything `Shell.tsx` imports: the engine would
  land in the first load. Stage code never imports Babylon at all (the import-scan guard).
- `scene.useRightHandedSystem = true` comes before any load (spec §03), or the loader mirrors `__root__`.
- The canvas is `position: absolute` (shell.css). As a grid item it sizes its cell from its own pixel buffer
  and grows without end.
- No colour is written here: the colour-literals guard scans this folder. Backdrop = the page's CSS; scene marks
  = `readRole()`.
- `LoadedBreed.boundsM` is the rest shape's box. Babylon does not refresh bounds for a pose or a morph.
- Nothing scales or centres the dog (spec §03A). The camera frames it.

Debt, written down:
- The contact shadow is a soft disc sized to the rest footprint, not a cast shadow: it does not follow a pose.
  Next: a shadow map when Pose ships.
- The scene draws every frame, also when nothing moves. Next: draw on demand, when phone battery is measured.
- The `renderScene` chunk is about 1.6 MB (380 kB gzipped): `@babylonjs/loaders/glTF/2.0` brings every glTF
  extension. Next: import only the extensions breed packages use, once Gate A fixes that list.
- The canvas has no focus ring (shell.css says why). Next: the view keys of §04A.
- A lost WebGL context is not handled; Babylon restores it by itself where the browser allows.
