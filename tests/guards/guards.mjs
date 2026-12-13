// The list of guards: the one place a guard is registered. `npm run guard` runs each `good` command on the repo;
// guards.test.ts runs each `bad` command on its committed failing fixture and expects it to fail.
// Add a guard HERE, with its tests/guards/<name>.bad/ fixture, or it is neither run nor shown to fail.

/** A guard of ours: node tests/guards/<name>.mjs <root>. */
const own = (name) => ({
  name,
  good: [`tests/guards/${name}.mjs`, '.'],
  bad: [`tests/guards/${name}.mjs`, `tests/guards/${name}.bad`],
});

export const GUARDS = [
  own('import-scan'),
  own('colour-literals'),
  own('skill-pins'),
  own('schema-check'),
  own('one-primary'),
  own('breeds-budget'),
  // The two vendored human-code scripts (vendor/skill-pins.json pins them; never edit them here).
  {
    name: 'folder-maps',
    good: ['vendor/human-code/folder-maps.mjs', 'src'],
    bad: ['vendor/human-code/folder-maps.mjs', 'tests/guards/folder-maps.bad/src'],
  },
  {
    name: 'commits-check',
    // Builds every commit after origin/main on its own, in a scratch worktree.
    good: ['vendor/human-code/commits-check.mjs'],
    // Trap: a git history cannot be a fixture, so the "bad" run checks the last commit with a command that
    // always fails. It needs HEAD~1 to exist (CI checks out full history for this).
    bad: ['vendor/human-code/commits-check.mjs', '--base', 'HEAD~1', '--cmd', 'node tests/guards/commits-check.bad/fail.mjs'],
  },
];
