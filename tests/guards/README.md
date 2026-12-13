# tests/guards/ - the rules that fail the build when broken

Start here: `guards.mjs` (the list), then `run-all.mjs` (`npm run guard`) and `guards.test.ts` (`npm test`).

Each guard is a plain Node script, `node tests/guards/<name>.mjs [root]`, that prints its findings, ends with
`<name>: N problem(s)` and exits 1 if N > 0. Each has a committed failing fixture, `<name>.bad/`, a tiny fake
repo root that breaks the rule; `guards.test.ts` runs the guard on it and expects the failure.

| Guard | Rule | Spec |
| --- | --- | --- |
| import-scan | `src/engine/` imports no React or Babylon; `src/stages/` imports no Babylon | §11 |
| colour-literals | no colour literal or inline style in `src/ui/`, `src/stages/`, `src/render/` | §04A |
| skill-pins | files copied from the skills hash-match `vendor/skill-pins.json` | §04A |
| schema-check | schemas compile; every fixture in `tests/fixtures/<name>/` validates; every schema has a fixture | §08 |
| one-primary | the primary class lives in one component, drawn in one place | §04A |
| breeds-budget | `breeds/` stays under `BREEDS_BUDGET_MB` | §01 |
| folder-maps (vendored) | a folder past 20 files has a README | §11 |
| commits-check (vendored) | every commit after `origin/main` builds on its own | §11 |

`lib.mjs` holds what the guards share (file listing, comment stripping, the report line).

Traps:
- The `.bad` folders hold broken code on purpose. `tsconfig.json` and the Vitest config exclude them; the guards
  scan only `<root>/src`, `<root>/schemas` and so on, so the repo run never reads them.
- `commits-check` has no folder-shaped fixture (a git history cannot be one): its bad run checks the last commit
  with a command that always fails. It adds a scratch git worktree in the system temp folder and removes it.
- Add a guard in `guards.mjs` and give it a `.bad` fixture in the same commit; the test fails without one.
