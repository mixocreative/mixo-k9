import { expect, test } from 'vitest';
import { listForBreed, loadCatalogue, type IndexEntry } from './loadCatalogue';

const entry = (id: string): IndexEntry => ({ kind: 'colour', id, version: 1, path: `colours/${id}/1.json` });
const colour = (id: string, more: object = {}) => ({ schemaVersion: '0.1.0', kind: 'colour', id, version: 1, name: { en: id }, hex: '#112233', ...more });

test('one bad item is left out with a diagnostic and the rest load', () => {
  const files: Record<string, unknown> = {
    'colours/good/1.json': colour('good'),
    'colours/no-hex/1.json': { ...colour('no-hex'), hex: undefined },
    'colours/liar/1.json': colour('someone-else'),
  };
  const read = (path: string) => { if (!(path in files)) throw new Error('not found'); return files[path]; };
  const catalogue = loadCatalogue([entry('good'), entry('no-hex'), entry('liar'), entry('missing')], read);
  expect(catalogue.items.map((item) => item.id)).toEqual(['good']);
  expect(catalogue.diagnostics.map((d) => `${d.path} ${d.code}`)).toEqual([
    'colours/no-hex/1.json CAT-SCHEMA', 'colours/liar/1.json CAT-PATH', 'colours/missing/1.json CAT-READ',
  ]);
});

test('a breed lists only the items whose needs it meets; a retired item is loaded but not listed', () => {
  const items = [colour('plain'), colour('needs-belly', { needs: { regions: ['belly'] } }), colour('old', { retired: true })];
  const catalogue = loadCatalogue(items.map((item) => entry(item.id)), (path) => items.find((item) => path.includes(`/${item.id}/`)));
  expect(catalogue.items).toHaveLength(3);
  expect(listForBreed(catalogue, { regions: ['body'] }).map((item) => item.id)).toEqual(['plain']);
  expect(listForBreed(catalogue, { regions: ['body', 'belly'] }).map((item) => item.id)).toEqual(['plain', 'needs-belly']);
});
