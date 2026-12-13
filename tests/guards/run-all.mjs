#!/usr/bin/env node
// Runs every guard in guards.mjs on the repo (npm run guard). Exit 1 if any fails; all are run either way.
import { spawnSync } from 'node:child_process';
import { GUARDS } from './guards.mjs';

const failed = GUARDS.filter((guard) => spawnSync(process.execPath, guard.good, { stdio: 'inherit' }).status !== 0);
console.log(`guard: ${GUARDS.length - failed.length} of ${GUARDS.length} pass${failed.length ? ` (failed: ${failed.map((g) => g.name).join(', ')})` : ''}`);
process.exit(failed.length ? 1 : 0);
