#!/usr/bin/env node
// Lists source folders with more than N files and no README: a folder of 60 files and no map is a navigation bug.
// Usage: node folder-maps.mjs [root=src] [--max 20]. Exit 1 if any folder needs a map.
import { readdirSync, statSync } from 'node:fs';
import path from 'node:path';

const root = process.argv[2] && !process.argv[2].startsWith('--') ? process.argv[2] : 'src';
const i = process.argv.indexOf('--max');
const max = i > 0 ? Number(process.argv[i + 1]) : 20;
const SKIP = new Set(['node_modules', '.git', 'dist', 'build', 'coverage']);
const missing = [];

function visit(dir) {
  const entries = readdirSync(dir);
  const files = entries.filter((e) => statSync(path.join(dir, e)).isFile());
  if (files.length > max && !files.some((f) => /^readme(\.|$)/i.test(f))) missing.push(`${dir} (${files.length} files)`);
  for (const e of entries) if (!SKIP.has(e) && statSync(path.join(dir, e)).isDirectory()) visit(path.join(dir, e));
}
visit(root);
for (const m of missing) console.log(`needs a README map: ${m}`);
console.log(`folder-maps: ${missing.length} folder(s) over ${max} files without a README`);
process.exit(missing.length ? 1 : 0);
