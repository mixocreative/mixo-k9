# src/stages/ - every screen, mode and dialog, and the moves between them

Start here: `registry.ts` (the list of stages and the table of allowed moves), then `goTo.ts` (the one function
that changes the stage and writes the move log).

| File | Job |
| --- | --- |
| registry.ts | declares each stage id, kind, title key, owner folder and gate; builds the table of allowed moves; pure data |
| goTo.ts | moves to a stage if the table allows it, logs one line per move |

The state itself (current stage, open dialog, move log) lives in `src/state/sessionStore.ts`.

**One folder per stage once it has more than one file.** At Gate 0 every stage is a placeholder with no file of
its own, so every `owner` in the registry is this folder. When a stage gets its first files, give it
`src/stages/<id>/` with a README (what the person does there, the ways in, the ways out and what each does to
their work) and point its `owner` at it; `registry.test.ts` checks the folder and README exist.

Traps:
- `registry.ts` must stay free of React, CSS and `import.meta`: the stage walk imports it from Node.
- Stage code never imports Babylon (the import-scan guard); the scene is reached through `src/render/`.
- A dialog closes back to the stage it opened over. `goTo` enforces it; the table alone would allow any stage.
- `restore` and `capability` moves are not in the table yet (see `buildMoves`).
