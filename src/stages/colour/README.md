# src/stages/colour/ - the Colour step and its Paint mode

What the person does here: gives the dog its coat. Colour (`colour`) is the quick start, a coat and a pattern
picked from the catalogue; Paint by hand (`colour.paint`) is where the dog becomes THEIR dog, because every
dog's markings are its own (DECISIONS D-COLOUR-1). Nothing here is lost by moving on: coat, pattern and paint
are in the project, so they are autosaved and in the saved file.
The Paint mode also shows the owner's photo rows (`../photos/`): lay a photo of the real dog over the model,
pick a colour from it, project its colours onto the dog.

| File | Job |
| --- | --- |
| ColourPanel.tsx | Colour: the coats (some bring a pattern and its colours), the patterns, the pattern's own colours and Shuffle, Lightness, Lighter belly |
| PaintPanel.tsx | Paint by hand: Paint or Look, brush, eraser and eyedropper, brush colour and the recent ones, size, soft edge, both sides at once, Undo, Redo, Clear, the four views |

Ways in and out. Colour is a step: any step key leads in and out. Paint by hand is a mode of it: in by the
Colour step's own key (`colour.go.colour.paint`), out by Done (`colour.paint.primary`), which is its only way
out besides the dialogs. Leaving the mode ends a close-up (the view goes back to the whole dog) and gives the
pointer back to the orbit; the paint stays.

Who does the work. The panels only set state: `src/state/projectStore.ts` (the coat, saved) and
`src/state/paintStore.ts` (how the brush is held, and the Undo steps: not saved). The strokes are made in
`src/render/syncCoat.ts`, which owns the pointer while the mode is on; the colours are composed by
`src/engine/colour/composeCoat.ts`, the function the export also calls.

Traps:
- Paint needs the DETAIL mesh, which arrives a few seconds after the dog. Until then the mode says so and a
  press on the dog paints nothing.
- No panel names a coat or a pattern: the lists are the catalogue's, filtered by what the breed has bones for.
- Undo is for strokes only. Picking a coat or a pattern is not undone by it (debt: spec §08A wants one undo for
  every command).
