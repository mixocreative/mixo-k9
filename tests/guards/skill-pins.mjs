#!/usr/bin/env node
// Guard: every file copied from a skill still hash-matches vendor/skill-pins.json (spec §04A Guards). No network.
// Usage: node skill-pins.mjs [root=.]
// A copied file is never edited here: change it in the skill, then re-copy and re-pin in one commit.
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { report } from './lib.mjs';

const root = process.argv[2] ?? '.';
const pins = JSON.parse(readFileSync(path.join(root, 'vendor/skill-pins.json'), 'utf8'));

const problems = [];
for (const [skill, pin] of Object.entries(pins.skills)) {
  for (const file of pin.files) {
    const copy = path.join(root, file.copy);
    if (!existsSync(copy)) { problems.push(`${file.copy}: missing (copied from ${skill} ${file.source})`); continue; }
    const sha256 = createHash('sha256').update(readFileSync(copy)).digest('hex');
    if (sha256 !== file.sha256) problems.push(`${file.copy}: differs from ${skill}@${pin.commit.slice(0, 8)} ${file.source}`);
  }
}
report('skill-pins', problems);
