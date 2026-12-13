// Shows every guard failing once on its committed .bad fixture: a guard never seen failing may pass vacuously.
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { expect, test } from 'vitest';
import { GUARDS } from './guards.mjs';

test.each(GUARDS)('guard $name fails on tests/guards/$name.bad', ({ name, bad }) => {
  expect(existsSync(`tests/guards/${name}.bad`), 'every guard has a committed failing fixture').toBe(true);
  const run = spawnSync(process.execPath, bad, { encoding: 'utf8' });
  // Exit 1 with the guard's own total line: it found the problem, it did not crash.
  expect(run.stdout).toContain(`${name}: `);
  expect(run.status).toBe(1);
}, 60_000);
