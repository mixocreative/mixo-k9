# src/stages/photos/ - the owner's own photos of their dog

What the person does here: adds up to four photos of their real dog (side, front, back, top), lays one half
see-through over the model to compare, and, in the Paint mode, takes colours from it: one colour with the
eyedropper, or the whole visible side with Project colours (spec §04B "Photos of the owner's dog").

| File | Job |
| --- | --- |
| PhotoRows.tsx | the rows: which view, add or replace or remove its photo, show it, opacity, size and place, and (Paint only) pick a colour, white balance, Project colours. Used by `FitPanel.tsx` and `colour/PaintPanel.tsx` |

It is not a stage: it has no id in the registry and no way in or out of its own. Leaving the step that shows
it takes the photo off the dog and frees the camera.

Who does the work: the photo is shrunk and decoded by `src/state/photoPixels.ts`, kept in the project
(`projectStore.photos`), drawn by `src/render/PhotoOverlay.tsx`, and turned into paint by
`src/engine/colour/photoProjection.ts` (called from `src/render/syncCoat.ts`).

Traps:
- **Privacy.** A photo never leaves the device: it is read in the browser and stored in the project file and
  the autosave. Do not add anything here that sends it anywhere, and keep the line that says so on screen.
- A photo is placed in metres on the dog, not in pixels on the screen (`PhotoPlace`), so the sliders' numbers
  are metres too.
- While a photo is shown the camera is held on that photo's view (it may zoom, not turn).
