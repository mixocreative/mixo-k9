#!/usr/bin/env node
// Guard: no colour literal and no inline style in src/ui/, src/stages/ or src/render/ (spec §04A Guards).
// Usage: node colour-literals.mjs [root=.]
// Colours are roles; the only file that may hold a colour value is the palette.
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { lineOf, listFiles, report, stripComments } from './lib.mjs';

const root = process.argv[2] ?? '.';
const DIRS = ['src/ui', 'src/stages', 'src/render'];
// Allowlists, each with its reason. Add to them only with one.
const MAY_HOLD_COLOURS = ['src/ui/styles/palette.css']; // the palette is where roles get their values
const MAY_SET_INLINE_STYLE = ['src/ui/ColourSwatch.tsx']; // a dog colour is content: the swatch sets --swatch inline

const HEX = /#[0-9a-fA-F]{3,8}\b/g;
const FUNCTION = /\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch)\(/g;
// Trap: `white` also sits inside `white-space`; the lookarounds keep a property name from matching.
const NAMED = /(?<![-\w])(?:white|black|red|green|blue|yellow|orange|purple|gray|grey)(?![-\w])/g;
const INLINE_STYLE = /\bstyle\s*=\s*\{|\.style\.(?:setProperty\(|\w+\s*=)/g;

const problems = [];
for (const dir of DIRS) {
  for (const file of listFiles(path.join(root, dir), ['.ts', '.tsx', '.css'])) {
    const local = path.relative(root, file).replaceAll('\\', '/');
    const text = stripComments(readFileSync(file, 'utf8'));
    const flag = (pattern, what) => {
      for (const match of text.matchAll(pattern)) problems.push(`${file}:${lineOf(text, match.index)} ${what} "${match[0]}"`);
    };
    if (!MAY_HOLD_COLOURS.includes(local)) {
      flag(HEX, 'colour literal');
      flag(FUNCTION, 'colour literal');
      if (file.endsWith('.css')) flag(NAMED, 'named colour');
    }
    if (!file.endsWith('.css') && !MAY_SET_INLINE_STYLE.includes(local)) flag(INLINE_STYLE, 'inline style');
  }
}
report('colour-literals', problems);
