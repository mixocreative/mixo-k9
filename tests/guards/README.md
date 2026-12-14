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
| schema-check | schemas compile; every fixture in `tests/fixtures/<name>/` validates; every schema has a fixture; every `breeds/**/manifest.json` and `breeds/breeds.json` validates | §08 |
| one-primary | the primary class lives in one component, drawn in one place | §04A |
| palette-roles | `palette.css` sets every colour role | §04A |
| catalogue-ids | no catalogue item id or breed id as a string in `src/` outside tests | §01 |
| breeds-budget | `breeds/` stays under `BREEDS_BUDGET_MB` | §01 |
| base-v2 | the v2 base mesh (`blender/base_v2/base_v2.summary.json`): bone names and parents equal `BONE_TABLE`, lids pivot at the eye, 5 tail bones over the minimum; socket rings' count, winding and start vertex (`spec.json`); quads per piece within the budget | D-BASE-2, D-SOCKET-1 |
| folder-maps (vendored) | a folder past 20 files has a README | §11 |
| commits-check (vendored) | every commit after `origin/main` builds on its own | §11 |

`lib.mjs` holds what the guards share (file listing, comment stripping, the report line).
`run-in-commit.mjs` is the wrapper `commits-check` runs its command through (see the trap below).

Traps:
- The `.bad` folders hold broken code on purpose. `tsconfig.json` and the Vitest config exclude them; the guards
  scan only `<root>/src`, `<root>/schemas` and so on, so the repo run never reads them.
- `commits-check` has no folder-shaped fixture (a git history cannot be one): its bad run checks the last commit
  with a command that always fails.
- **`commits-check` can empty `node_modules` on Windows if run bare.** The vendored script links `node_modules`
  into its scratch worktree as a junction and removes the worktree with git, which deletes through the junction.
  `guards.mjs` therefore runs it with the temp folder set to `.tmp/` inside the repo and every command wrapped in
  `run-in-commit.mjs`, which unlinks the junction first. Never run `vendor/human-code/commits-check.mjs` directly
  here; if `node_modules` is ever emptied, `npm ci` restores it. The fix belongs in the human-code skill.
- Add a guard in `guards.mjs` and give it a `.bad` fixture in the same commit; the test fails without one.
