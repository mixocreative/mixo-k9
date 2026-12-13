#!/usr/bin/env node
// Runs every guard in guards.mjs on the repo (npm run guard). Exit 1 if any fails; all are run either way.
import { spawnSync } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { GUARDS, SCRATCH } from './guards.mjs';

mkdirSync(SCRATCH, { recursive: true });
const run = (guard) => spawnSync(process.execPath, guard.good, { stdio: 'inherit', env: { ...process.env, ...guard.env } });
const failed = GUARDS.filter((guard) => run(guard).status !== 0);
console.log(`guard: ${GUARDS.length - failed.length} of ${GUARDS.length} pass${failed.length ? ` (failed: ${failed.map((g) => g.name).join(', ')})` : ''}`);
process.exit(failed.length ? 1 : 0);
