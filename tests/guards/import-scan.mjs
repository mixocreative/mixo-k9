#!/usr/bin/env node
// Guard: src/engine/ never imports React or Babylon, and src/stages/ never imports Babylon (spec §11).
// Usage: node import-scan.mjs [root=.]
// Trap: this reads direct imports only. A stage that reaches Babylon through src/render is the intended path.
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { lineOf, listFiles, report, stripComments } from './lib.mjs';

const root = process.argv[2] ?? '.';
const RULES = [
  { dir: 'src/engine', banned: /^(react|react-dom|@babylonjs)(\/|$)/, why: 'the engine is pure: it runs unchanged in the worker and in Node' },
  { dir: 'src/stages', banned: /^@babylonjs(\/|$)/, why: 'the scene lives outside React: stages reach it through src/render' },
];
const IMPORT = /(?:\bfrom\s*|\bimport\s*\(\s*|\bimport\s+)['"]([^'"]+)['"]/g;

const problems = [];
for (const rule of RULES) {
  for (const file of listFiles(path.join(root, rule.dir), ['.ts', '.tsx'])) {
    const text = stripComments(readFileSync(file, 'utf8'));
    for (const match of text.matchAll(IMPORT)) {
      if (rule.banned.test(match[1])) problems.push(`${file}:${lineOf(text, match.index)} imports "${match[1]}" (${rule.why})`);
    }
  }
}
report('import-scan', problems);
