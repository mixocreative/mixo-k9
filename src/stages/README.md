# src/stages/ - every screen, mode and dialog, and the moves between them

Start here: `registry.ts` (the list of stages and the table of allowed moves), then `goTo.ts` (the one function
that changes the stage and writes the move log).

| File | Job |
| --- | --- |
| registry.ts | declares each stage id, kind, title key, owner folder and gate; builds the table of allowed moves; pure data |
| goTo.ts | moves to a stage if the table allows it, logs one line per move |
| handles.ts | names the `data-ui` handle of every move key; picks the one primary action of a view; pure |
| Shell.tsx | the frame: header, step list, the stage's panel and its ways out, status line; `PANELS` says which stage draws which panel; starts the app |
| StageDialog.tsx | a dialog stage as a modal over the current stage |
| BreedPanel.tsx | Breed: the breeds of `breeds.json`, one key each |
| FitPanel.tsx | Fit: one slider per shape-key pair the manifest lists, grouped Body / Head / Legs / Tail (`FIT_SECTIONS`); the shoulder height readout; the Ears and Tail rows ("Breed's own" and the catalogue parts the breed has bones for) |
| colour/ | Colour and its Paint by hand mode: `colour/README.md` |
| photos/ | the rows for the owner's own photos of their dog, shown in Fit and in Paint by hand: `photos/README.md` |
| pose/PosePanel.tsx | Pose: the catalogue's poses as a thumbnail tile grid (`PartTile`, whole-dog picture), the "needs a base" note, and the four rig sliders |
| ExportSetupPanel.tsx | Export: print profile, file type, size (target height or ratio) |
| ExportRunningPanel.tsx | Exporting: the phase and the progress bar |
| ExportResultPanel.tsx | Result: Printable or Failed, the reasons, the size, Download |
| ProjectOpenPanel.tsx | the Open dialog: pick a project file, or start a new dog |
| SaveKey.tsx | the Save key, in every stage's controls: downloads the project file |

A panel reads stores and calls commands of `src/state/projectStore.ts`; it holds no state of its own, except the
Open dialog's "this file could not be opened" message. The controls it draws are `src/ui/` components.

**How a move gets its key.** `handles.ts` decides: a move to a step is a key of the step list
(`shell.steps.<to>`); the view's main action is the one primary (`<stage>.primary`); a dialog has `<dialog>.close`;
every other allowed move gets its own key in the controls (`<from>.go.<to>`), so no way out exists only in the
table. The stage walk presses each of them. `?where=1` shows the names on screen.

The state itself (current stage, open dialog, move log) lives in `src/state/sessionStore.ts`.

**How an export moves.** Export's primary key moves to `export.running`. `src/state/exportJob.ts` follows the
stage: arriving there starts the worker, leaving it (Cancel) ends the worker, and the worker's answer moves to
`export.result` by itself (`exportDone` or `exportFailed`: the two moves with no key). So the stage table stays
the one description of the flow, and a job can never run under another stage.

**One folder per stage once it has more than one file.** Colour has one (`colour/`: its panel and its Paint
mode's); each other built stage is one panel file so far, so its `owner` in the registry is still this folder.
When a stage gets its second file, give it
`src/stages/<id>/` with a README (what the person does there, the ways in, the ways out and what each does to
their work) and point its `owner` at it; `registry.test.ts` checks the folder and README exist.

Traps:
- `registry.ts` must stay free of React, CSS and `import.meta`: the stage walk imports it from Node.
- Stage code never imports Babylon (the import-scan guard); the scene is reached through `src/render/`.
- A dialog closes back to the stage it opened over. `goTo` enforces it; the table alone would allow any stage.
- `exportDone` and `exportFailed` have no key (`keysForMove` returns none): only the export job makes them. A
  key for either would let a person reach a result that no export produced.
- "Failed" on the result is two different things: the file was made and is not a solid (reasons listed, no
  download), or the export could not run (`error.EXPORT-*`). Both arrive by `exportFailed`.
- A panel never names a breed, pose or colour id: lists come from `breeds.json` and the catalogue (the
  `catalogue-ids` guard). The words of a fit slider or rig control are looked up by its id with `tOr`, and
  fall back to the id, so new content shows up before its translation does.
- `restore` and `capability` moves are not in the table yet (see `buildMoves`).
