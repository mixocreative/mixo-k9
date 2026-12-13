#!/usr/bin/env node
// Runs one command inside the scratch worktree that commits-check made, after unlinking its node_modules link.
// Usage (as the --cmd of vendor/human-code/commits-check.mjs): node run-in-commit.mjs <command...>
//
// Trap, and why this file exists (it cost a wiped node_modules on 2026-12-14): the vendored script links the
// main checkout's node_modules into the worktree as a junction and ends with `git worktree remove --force`.
// Git for Windows deletes THROUGH a junction, so that removal empties the real node_modules. Unlinking the
// junction first removes only the link. The build still finds its packages because guards.mjs puts the scratch
// worktree inside the repo (.tmp/), where Node, npm and tsc all look in the parent folders' node_modules.
import { spawnSync } from 'node:child_process';
import { lstatSync, rmSync } from 'node:fs';

if (lstatSync('node_modules', { throwIfNoEntry: false })?.isSymbolicLink()) rmSync('node_modules');
const run = spawnSync(process.argv.slice(2).join(' '), { stdio: 'inherit', shell: true });
process.exit(run.status ?? 1);
