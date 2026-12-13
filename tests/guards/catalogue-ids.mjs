#!/usr/bin/env node
// Guard: code never names content (spec §01 rule 3). No catalogue item id or breed id appears as a string in
// src/ outside tests; every list on screen comes from the catalogue or breeds.json.
// Usage: node catalogue-ids.mjs [root=.]
// Ids are the folder names: catalogue/<kind>/<id>/ and breeds/<id>/.
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import path from 'node:path';
import { lineOf, listFiles, report, stripComments } from './lib.mjs';

const root = process.argv[2] ?? '.';
const folders = (dir) => (existsSync(dir) ? readdirSync(dir).filter((name) => statSync(path.join(dir, name)).isDirectory()) : []);
const ids = [
  ...folders(path.join(root, 'catalogue')).flatMap((kind) => folders(path.join(root, 'catalogue', kind))),
  ...folders(path.join(root, 'breeds')),
];

const problems = [];
const escaped = ids.map((id) => id.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
// The id as a whole string ('sit'), or as the id part of a reference ('sit@1').
const NAMED = ids.length ? new RegExp(`(['"\`])(?:${escaped.join('|')})(?:@\\d+)?\\1`, 'g') : null;
for (const file of NAMED ? listFiles(path.join(root, 'src'), ['.ts', '.tsx']) : []) {
  if (/\.test\.tsx?$/.test(file)) continue;
  const text = stripComments(readFileSync(file, 'utf8'));
  for (const match of text.matchAll(NAMED)) problems.push(`${file}:${lineOf(text, match.index)} names content ${match[0]}; read it from the catalogue or breeds.json`);
}
console.log(`catalogue-ids: ${ids.length} id(s) checked`);
report('catalogue-ids', problems);
