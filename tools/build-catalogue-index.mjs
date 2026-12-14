#!/usr/bin/env node
// Builds catalogue/index.json from the catalogue folders (spec §01 rule 2: indexes are generated, never
// hand-edited, so two additions never conflict). Usage: npm run gen:catalogue (also runs before dev, build, test).
// The index is not committed (.gitignore). An item is catalogue/<kind folder>/<id>/<version>.json.
// `node tools/build-catalogue-index.mjs <root>` indexes another catalogue root (a test one, K9_CATALOGUE_ROOT).
import { readdirSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

/** Folder name to item kind. A new kind is one line here, one schema, and one folder. */
export const KIND_OF_FOLDER = { poses: 'pose', colours: 'colour', markings: 'markings', patterns: 'pattern', collars: 'collar', ears: 'ear', tails: 'tail' };

/**
 * The index for a list of paths relative to catalogue/ ("colours/tan/1.json").
 * Output: { kind, id, version, path } per item file, sorted by path; anything else in the folder is ignored.
 * Pure, so a test can ask what the index would be with one more file without writing one.
 */
export function indexFromPaths(paths) {
  return paths
    .map((path) => {
      const match = /^([a-z]+)\/([a-z0-9][a-z0-9-]*)\/([1-9][0-9]*)\.json$/.exec(path);
      const kind = match && KIND_OF_FOLDER[match[1]];
      return kind ? { kind, id: match[2], version: Number(match[3]), path } : null;
    })
    .filter(Boolean)
    .sort((a, b) => (a.path < b.path ? -1 : 1));
}

/** Every file under catalogue/, as paths relative to it with forward slashes. */
export function listCataloguePaths(root = 'catalogue') {
  return readdirSync(root, { recursive: true }).map((entry) => String(entry).replaceAll('\\', '/'));
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const root = process.argv[2] ?? 'catalogue';
  const index = {
    generated: 'GENERATED FILE: do not edit. Source: the folders of catalogue/. Regenerate: npm run gen:catalogue',
    items: indexFromPaths(listCataloguePaths(root)),
  };
  writeFileSync(`${root}/index.json`, `${JSON.stringify(index, null, 2)}\n`);
  console.log(`${root}/index.json: ${index.items.length} item(s)`);
}
