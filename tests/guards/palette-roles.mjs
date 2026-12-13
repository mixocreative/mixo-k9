#!/usr/bin/env node
// Guard: the palette fills every colour role (spec §04A Guards). Usage: node palette-roles.mjs [root=.]
// A role left unset draws nothing: text with no colour, a key with no fill.
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { report, stripComments } from './lib.mjs';

const root = process.argv[2] ?? '.';
// The skill's roles (the list in the header of tokens.css), then k9's scene roles (spec §04A).
const ROLES = [
  'paper', 'surface', 'sunken', 'line', 'line-strong', 'ink', 'muted',
  'primary', 'primary-hover', 'primary-ink',
  'accent', 'accent-strong', 'accent-soft', 'selected', 'note', 'signal', 'brand',
  'warning', 'success', 'info',
  'k9-region', 'k9-problem', 'k9-left', 'k9-right',
];
const palette = stripComments(readFileSync(path.join(root, 'src/ui/styles/palette.css'), 'utf8'));
const problems = ROLES.filter((role) => !new RegExp(`--${role}\\s*:\\s*\\S`).test(palette))
  .map((role) => `src/ui/styles/palette.css: role --${role} is not set`);
report('palette-roles', problems);
