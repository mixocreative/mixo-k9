#!/usr/bin/env node
// Runs a check on EVERY unpushed commit, not just the tip: a push of three commits where two fail to build alone
// passes a tip-only check. Usage: node commits-check.mjs [--base origin/main] [--cmd "npm run build"]
// Uses a scratch git worktree, so your working tree is never touched. Exit 1 if any commit fails.
import { execSync } from 'node:child_process';
import { mkdtempSync, rmSync, existsSync, symlinkSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';

const arg = (name, fallback) => { const i = process.argv.indexOf(name); return i > 0 ? process.argv[i + 1] : fallback; };
const base = arg('--base', 'origin/main');
const cmd = arg('--cmd', 'npm run build');
const sh = (c, opts = {}) => execSync(c, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'], ...opts });

const commits = sh(`git rev-list --reverse ${base}..HEAD`).split('\n').filter(Boolean);
if (!commits.length) { console.log(`commits-check: nothing after ${base}`); process.exit(0); }
const dir = mkdtempSync(path.join(tmpdir(), 'commits-check-'));
let failed = 0;
try {
  sh(`git worktree add --detach "${dir}" ${commits[0]}`);
  // Reuse the main checkout's node_modules: a fresh install per commit is the cost that makes people skip this.
  if (existsSync('node_modules')) symlinkSync(path.resolve('node_modules'), path.join(dir, 'node_modules'), 'junction');
  for (const sha of commits) {
    sh(`git checkout --quiet --detach ${sha}`, { cwd: dir });
    const subject = sh(`git log -1 --format=%s ${sha}`).trim();
    try { sh(cmd, { cwd: dir }); console.log(`ok    ${sha.slice(0, 8)} ${subject}`); }
    catch (e) { failed += 1; console.log(`FAIL  ${sha.slice(0, 8)} ${subject}\n${String(e.stdout ?? '').slice(-2000)}`); }
  }
} finally {
  try { sh(`git worktree remove --force "${dir}"`); } catch { rmSync(dir, { recursive: true, force: true }); }
}
console.log(`commits-check: ${commits.length - failed} of ${commits.length} pass "${cmd}"`);
process.exit(failed ? 1 : 0);
