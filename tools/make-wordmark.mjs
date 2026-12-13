#!/usr/bin/env node
// Regenerates public/wordmark.svg with the mixo-app-style generator and stamps the generated-file header on it.
// Usage: npm run gen:wordmark [-- <path to the mixo-app-style skill>]   (default S:/ai/skills/mixo-app-style)
// Needs Python with fonttools and the two Atkinson Hyperlegible Next variable fonts installed (the generator
// says where it looks). Run it on the owner's machine only; the output is committed, CI never runs this.
import { execFileSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';

const skill = process.argv[2] ?? 'S:/ai/skills/mixo-app-style';
const out = 'public/wordmark.svg';
// Trap: two hyphens in a row are illegal inside an XML comment; the browser then refuses the whole file as an
// image and the wordmark silently disappears. Keep CSS variable names (which start with two) out of this text.
const HEADER = `<!-- GENERATED FILE: do not edit. Source: mixo-app-style wordmark/make_wordmark.py, product "K9".
     Regenerate: npm run gen:wordmark. If the width in the viewBox changes, change the wordmark ratio in
     src/ui/styles/shell.css to match. -->\n`;

console.log(execFileSync('python', [`${skill}/wordmark/make_wordmark.py`, 'K9', out], { encoding: 'utf8' }).trim());
writeFileSync(out, HEADER + readFileSync(out, 'utf8'));
