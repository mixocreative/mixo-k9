#!/usr/bin/env node
// Guard: one primary key per stage and mode (spec §04A), the static half.
// Usage: node one-primary.mjs [root=.]
// How it holds: the `primary` class is written in ONE component (src/ui/PrimaryKey.tsx) and that component is
// drawn in ONE place (the shell), which picks the one main action of the current view. A stage that drew its
// own primary would make two. The stage walk checks the other half: exactly one primary visible on screen.
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { lineOf, listFiles, report, stripComments } from './lib.mjs';

const root = process.argv[2] ?? '.';
const HOME = 'src/ui/PrimaryKey.tsx';
const PRIMARY_CLASS = /className\s*=\s*(?:\{\s*)?[`'"][^`'"]*(?<![-\w])primary(?![-\w])/g;
const PRIMARY_KEY = /<PrimaryKey\b/g;

const problems = [];
const drawnAt = [];
for (const file of listFiles(path.join(root, 'src'), ['.tsx'])) {
  const local = path.relative(root, file).replaceAll('\\', '/');
  if (local === HOME) continue;
  const text = stripComments(readFileSync(file, 'utf8'));
  for (const match of text.matchAll(PRIMARY_CLASS)) problems.push(`${file}:${lineOf(text, match.index)} writes the primary class; use the shell's one PrimaryKey`);
  for (const match of text.matchAll(PRIMARY_KEY)) drawnAt.push(`${file}:${lineOf(text, match.index)}`);
}
if (drawnAt.length > 1) problems.push(`PrimaryKey is drawn in ${drawnAt.length} places (one allowed): ${drawnAt.join(', ')}`);
report('one-primary', problems);
