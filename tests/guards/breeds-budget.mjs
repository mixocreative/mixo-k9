#!/usr/bin/env node
// Guard: breeds/ in the working tree, _fixture included, stays under BREEDS_BUDGET_MB (spec §01 Deployment).
// Usage: node breeds-budget.mjs [root=.]
// The budget is read from src/engine/limits.ts so the number lives in one place.
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import path from 'node:path';
import { report } from './lib.mjs';

const root = process.argv[2] ?? '.';
const limits = readFileSync(path.join(root, 'src/engine/limits.ts'), 'utf8');
const budgetMb = Number(limits.match(/export const BREEDS_BUDGET_MB = ([\d.e-]+)/)?.[1]);
const breeds = path.join(root, 'breeds');
const bytes = !existsSync(breeds) ? 0 : readdirSync(breeds, { recursive: true })
  .map((entry) => statSync(path.join(breeds, String(entry))))
  .reduce((sum, stat) => sum + (stat.isFile() ? stat.size : 0), 0);
const sizeMb = bytes / (1024 * 1024);

const problems = [];
if (!Number.isFinite(budgetMb)) problems.push('src/engine/limits.ts: BREEDS_BUDGET_MB not found');
else if (sizeMb > budgetMb) problems.push(`breeds/ is ${sizeMb.toFixed(3)} MB, over the ${budgetMb} MB budget`);
console.log(`breeds/: ${sizeMb.toFixed(3)} MB of ${budgetMb} MB`);
report('breeds-budget', problems);
