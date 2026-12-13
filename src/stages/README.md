# src/stages/ - every screen, mode and dialog, and the moves between them

Start here: `registry.ts` (the list of stages and the table of allowed moves), then `goTo.ts` (the one function
that changes the stage and writes the move log).

| File | Job |
| --- | --- |
| registry.ts | declares each stage id, kind, title key, owner folder and gate; builds the table of allowed moves; pure data |
| goTo.ts | moves to a stage if the table allows it, logs one line per move |
| handles.ts | names the `data-ui` handle of every move key; picks the one primary action of a view; pure |
| Shell.tsx | the frame: header, step list, the stage's area and controls, status line; draws every placeholder stage |
| StageDialog.tsx | a dialog stage as a modal over the current stage |

**How a move gets its key.** `handles.ts` decides: a move to a step is a key of the step list
(`shell.steps.<to>`); the view's main action is the one primary (`<stage>.primary`); a dialog has `<dialog>.close`;
every other allowed move gets its own key in the controls (`<from>.go.<to>`), so no way out exists only in the
table. The stage walk presses each of them. `?where=1` shows the names on screen.

The state itself (current stage, open dialog, move log) lives in `src/state/sessionStore.ts`.

**One folder per stage once it has more than one file.** At Gate 0 every stage is a placeholder with no file of
its own, so every `owner` in the registry is this folder. When a stage gets its first files, give it
`src/stages/<id>/` with a README (what the person does there, the ways in, the ways out and what each does to
their work) and point its `owner` at it; `registry.test.ts` checks the folder and README exist.

Traps:
- `registry.ts` must stay free of React, CSS and `import.meta`: the stage walk imports it from Node.
- Stage code never imports Babylon (the import-scan guard); the scene is reached through `src/render/`.
- A dialog closes back to the stage it opened over. `goTo` enforces it; the table alone would allow any stage.
- `export.running` has two stand-in keys ("Placeholder: export finishes / fails") because no worker exists yet;
  Gate B replaces them with the worker's `done` and `failed` messages.
- `restore` and `capability` moves are not in the table yet (see `buildMoves`).
