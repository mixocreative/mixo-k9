// The list of guards: the one place a guard is registered. `npm run guard` runs each `good` command on the repo;
// guards.test.ts runs each `bad` command on its committed failing fixture and expects it to fail.
// Add a guard HERE, with its tests/guards/<name>.bad/ fixture, or it is neither run nor shown to fail.

import path from 'node:path';

const here = (file) => path.resolve('tests/guards', file).replaceAll('\\', '/');
// commits-check makes its scratch worktree in the system temp folder. It must be INSIDE the repo instead (.tmp/,
// gitignored), and every command must go through run-in-commit.mjs: that file's header says what happens otherwise.
// Absolute paths, because the command runs in the worktree of an older commit that may not have these files.
export const SCRATCH = path.resolve('.tmp');
const IN_COMMIT = `node "${here('run-in-commit.mjs')}"`;

/** A guard of ours: node tests/guards/<name>.mjs <root>. */
const own = (name) => ({
  name,
  env: {},
  good: [`tests/guards/${name}.mjs`, '.'],
  bad: [`tests/guards/${name}.mjs`, `tests/guards/${name}.bad`],
});

export const GUARDS = [
  own('import-scan'),
  own('colour-literals'),
  own('skill-pins'),
  own('schema-check'),
  own('one-primary'),
  own('palette-roles'),
  own('catalogue-ids'),
  own('breeds-budget'),
  own('base-v2'),
  // The two vendored human-code scripts (vendor/skill-pins.json pins them; never edit them here).
  {
    name: 'folder-maps',
    env: {},
    good: ['vendor/human-code/folder-maps.mjs', 'src'],
    bad: ['vendor/human-code/folder-maps.mjs', 'tests/guards/folder-maps.bad/src'],
  },
  {
    name: 'commits-check',
    env: { TMPDIR: SCRATCH, TEMP: SCRATCH, TMP: SCRATCH },
    // Builds every commit after origin/main on its own, in a scratch worktree.
    good: ['vendor/human-code/commits-check.mjs', '--cmd', `${IN_COMMIT} npm run build`],
    // Trap: a git history cannot be a fixture, so the "bad" run checks the last commit with a command that
    // always fails. It needs HEAD~1 to exist (CI checks out full history for this).
    bad: ['vendor/human-code/commits-check.mjs', '--base', 'HEAD~1', '--cmd', `${IN_COMMIT} node "${here('commits-check.bad/fail.mjs')}"`],
  },
];
