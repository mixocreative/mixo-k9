#!/usr/bin/env node
// Guard: every schema in schemas/ compiles, every fixture in tests/fixtures/<name>/ validates against
// schemas/<name>.schema.json, and so does the real content in breeds/: each package's manifest.json and
// breeds.json (JSON Schema 2020-12, ajv). Usage: node schema-check.mjs [root=.]
// A schema with no fixture fails too: an unexercised schema is one nobody knows is wrong.
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import Ajv2020 from 'ajv/dist/2020.js';
import { listFiles, report } from './lib.mjs';

const root = process.argv[2] ?? '.';
const schemaDir = path.join(root, 'schemas');
const fixtureDir = path.join(root, 'tests/fixtures');
const readJson = (file) => JSON.parse(readFileSync(file, 'utf8'));

const problems = [];
const ajv = new Ajv2020({ allErrors: true });
const validators = new Map();
// All schemas are added before any is compiled, so a $ref from one file to another resolves.
const schemaFiles = listFiles(schemaDir, ['.json']);
if (!schemaFiles.length) problems.push('schemas/: no schema found (a check of nothing passes for the wrong reason)');
for (const file of schemaFiles) {
  try { ajv.addSchema(readJson(file), path.basename(file)); } catch (error) { problems.push(`${file}: ${error.message}`); }
}
for (const file of schemaFiles) {
  try { validators.set(path.basename(file), ajv.getSchema(path.basename(file))); } catch (error) { problems.push(`${file}: ${error.message}`); }
}

const fixtureSets = existsSync(fixtureDir) ? readdirSync(fixtureDir) : [];
for (const set of fixtureSets) {
  const validate = validators.get(`${set}.schema.json`);
  if (!validate) { problems.push(`tests/fixtures/${set}/: no schemas/${set}.schema.json`); continue; }
  for (const file of listFiles(path.join(fixtureDir, set), ['.json'])) {
    if (!validate(readJson(file))) problems.push(`${file}: ${ajv.errorsText(validate.errors)}`);
  }
}
for (const name of validators.keys()) {
  const set = name.replace(/\.schema\.json$/, '');
  if (name.endsWith('.schema.json') && !fixtureSets.includes(set)) problems.push(`schemas/${name}: no fixture in tests/fixtures/${set}/`);
}

// The released content, not just examples of it: a hand-edited manifest or index fails here.
const checkContent = (file, schemaName) => {
  const validate = validators.get(schemaName);
  if (!validate) problems.push(`${file}: no schemas/${schemaName}`);
  else if (!validate(readJson(file))) problems.push(`${file}: ${ajv.errorsText(validate.errors)}`);
};
const breedsDir = path.join(root, 'breeds');
for (const file of listFiles(breedsDir, ['/manifest.json'])) checkContent(file, 'manifest.schema.json');
if (existsSync(path.join(breedsDir, 'breeds.json'))) checkContent(path.join(breedsDir, 'breeds.json'), 'breeds-index.schema.json');
report('schema-check', problems);
