// T14 (spec §09): every catalogue item against the fixture breed, every package in breeds/ re-hashed, and
// proof that adding an item touches nothing else.
import { createHash } from 'node:crypto';
import { readdirSync, readFileSync } from 'node:fs';
import { expect, test } from 'vitest';
import { validateSchema } from '../../src/assets/validateSchema';
import { listForBreed, loadCatalogue, type IndexEntry } from '../../src/catalogue/loadCatalogue';
import { indexFromPaths, listCataloguePaths } from '../../tools/build-catalogue-index.mjs';

const readJson = (file: string) => JSON.parse(readFileSync(file, 'utf8'));
const sha256 = (file: string) => createHash('sha256').update(readFileSync(file)).digest('hex');
const readItem = (path: string) => readJson(`catalogue/${path}`);
const index = readJson('catalogue/index.json').items as IndexEntry[];
const [fixtureRev] = readdirSync('breeds/_fixture');
const fixtureManifest = `breeds/_fixture/${fixtureRev}/manifest.json`;
const fixtureBreed = readJson(fixtureManifest);

test('the generated index matches the catalogue folders', () => {
  expect(index).toEqual(indexFromPaths(listCataloguePaths()));
  expect(index.length).toBeGreaterThan(0);
});

// Every package in breeds/, the fixture and the released ones alike. This is the re-hash spec §08 asks of CI:
// a payload file or manifest edited in place no longer matches, and fails here.
const packageDirs = readdirSync('breeds', { withFileTypes: true })
  .filter((entry) => entry.isDirectory())
  .flatMap((breed) => readdirSync(`breeds/${breed.name}`).map((rev) => `breeds/${breed.name}/${rev}`));

test.each(packageDirs)('%s is a valid package: schema, folder named by the manifest hash, every file hash', (dir) => {
  const manifest = readJson(`${dir}/manifest.json`);
  expect(validateSchema('manifest.schema.json', manifest)).toBe(null);
  expect(`breeds/${manifest.id}/${sha256(`${dir}/manifest.json`).slice(0, 12)}`).toBe(dir);
  for (const file of manifest.files) expect(sha256(`${dir}/${file.path}`), file.path).toBe(file.sha256);
  expect(readdirSync(dir, { recursive: true }).length, 'no file outside the manifest').toBe(manifest.files.length + 1);
});

test('breeds.json fits its schema and every revision it names is a package in breeds/', () => {
  const breedsIndex = readJson('breeds/breeds.json') as Record<string, { live: string; previous?: string }>;
  expect(validateSchema('breeds-index.schema.json', breedsIndex)).toBe(null);
  for (const [id, entry] of Object.entries(breedsIndex)) {
    for (const rev of [entry.live, entry.previous].filter((rev) => rev !== undefined)) {
      expect(sha256(`breeds/${id}/${rev.slice(0, 12)}/manifest.json`), `${id} ${rev}`).toBe(rev);
    }
  }
});

test('every catalogue item loads; a breed lists the items it has the bones for and no others, with no error', () => {
  const catalogue = loadCatalogue(index, readItem);
  expect(catalogue.diagnostics).toEqual([]);
  // The fixture breed has two bones: a pose that turns a leg is hidden from it, not broken by it (rule 4).
  const offered = listForBreed(catalogue, fixtureBreed);
  const hasBones = (item: (typeof catalogue.items)[number]) => (item.needs?.bones ?? []).every((bone) => bone in fixtureBreed.boneMap);
  // A retired item is never listed, whatever it needs (pattern-blaze 1, which needs no bone at all).
  expect(offered).toEqual(catalogue.items.filter((item) => !item.retired && hasBones(item)));
  expect(offered.length).toBeGreaterThan(0);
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
