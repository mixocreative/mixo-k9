// T14 at Gate 0 (spec §09): every catalogue item against every breed in breeds/ (only _fixture so far), and
// proof that adding an item touches nothing else.
import { createHash } from 'node:crypto';
import { readdirSync, readFileSync } from 'node:fs';
import { expect, test } from 'vitest';
import { validateSchema } from '../../src/assets/validateSchema';
import { listForBreed, loadCatalogue, type IndexEntry } from '../../src/catalogue/loadCatalogue';
import { indexFromPaths, listCataloguePaths } from '../../tools/build-catalogue-index.mjs';

const readJson = (file: string) => JSON.parse(readFileSync(file, 'utf8'));
const readItem = (path: string) => readJson(`catalogue/${path}`);
const index = readJson('catalogue/index.json').items as IndexEntry[];
const [fixtureRev] = readdirSync('breeds/_fixture');
const fixtureManifest = `breeds/_fixture/${fixtureRev}/manifest.json`;
const fixtureBreed = readJson(fixtureManifest);

test('the generated index matches the catalogue folders', () => {
  expect(index).toEqual(indexFromPaths(listCataloguePaths()));
  expect(index.length).toBeGreaterThan(0);
});

test('the fixture breed is a valid package: its manifest fits the schema and its folder is the manifest\'s hash', () => {
  expect(validateSchema('manifest.schema.json', fixtureBreed)).toBe(null);
  expect(createHash('sha256').update(readFileSync(fixtureManifest)).digest('hex').slice(0, 12)).toBe(fixtureRev);
});

test('every catalogue item loads and is usable by the fixture breed', () => {
  const catalogue = loadCatalogue(index, readItem);
  expect(catalogue.diagnostics).toEqual([]);
  expect(listForBreed(catalogue, fixtureBreed)).toEqual(catalogue.items);
});

test('adding a second item changes no other index entry and no other loaded item', () => {
  const before = loadCatalogue(index, readItem);
  const added = readJson('tests/fixtures/catalogue-colour/ok.json');
  const addedPath = `colours/${added.id}/${added.version}.json`;

  const indexAfter = indexFromPaths([...listCataloguePaths(), addedPath]) as IndexEntry[];
  const after = loadCatalogue(indexAfter, (path) => (path === addedPath ? added : readItem(path)));

  expect(indexAfter.filter((entry) => entry.path !== addedPath)).toEqual(index);
  expect(after.diagnostics).toEqual([]);
  expect(after.items.filter((item) => item.id !== added.id)).toEqual(before.items);
  expect(listForBreed(after, fixtureBreed).map((item) => item.id)).toContain(added.id);
});
