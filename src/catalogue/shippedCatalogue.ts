// The catalogue as shipped with this build: every item file under catalogue/, checked by loadCatalogue.
// Items are a few hundred bytes each, so they are bundled rather than fetched; breeds (megabytes) are fetched.
// The files an item names beside it (an ear's solid and thumbnail) are built as assets and fetched by URL.
// Trap: catalogue/index.json is generated before dev, build and test (`npm run gen:catalogue`) and not committed.
// `@k9-catalogue` is catalogue/, or K9_CATALOGUE_ROOT on the dev server and in tests (vite.config.ts): a test
// catalogue outside the shipped one (base v2's parts, `.tmp/dogbuild/v2/catalogue`).
import { listForBreed, loadCatalogue, type BreedOffer, type CatalogueItem, type CatalogueKind, type IndexEntry } from './loadCatalogue';

/** A glob's keys as paths inside the catalogue root ("ears/ear-drop/1.json"): Vite spells an aliased root its own way. */
const byCataloguePath = <Value>(files: Record<string, Value>) =>
  Object.fromEntries(Object.entries(files).map(([key, value]) => [key.split('/').slice(-3).join('/'), value]));

const index = Object.values(import.meta.glob<{ items: IndexEntry[] }>('@k9-catalogue/index.json', { eager: true, import: 'default' }))[0];

const files = byCataloguePath(import.meta.glob('@k9-catalogue/*/*/*.json', { eager: true, import: 'default' }));

const besideUrls = byCataloguePath(import.meta.glob<string>('@k9-catalogue/*/*/*.{glb,png}', { eager: true, query: '?url', import: 'default' }));

export const SHIPPED_CATALOGUE = loadCatalogue(index.items, (path) => {
  const item = files[path];
  if (!item) throw new Error(`${path} is in the index but not in the build`);
  return item;
});

/** The items of one kind a breed can use, in catalogue order. */
export function listItems<Item extends CatalogueItem>(kind: CatalogueKind, breed: BreedOffer): Item[] {
  return listForBreed(SHIPPED_CATALOGUE, breed).filter((item) => item.kind === kind) as Item[];
}

/** The reference a project stores for an item: `id@version` (spec §01 rule 5). */
export const itemRef = (item: CatalogueItem) => `${item.id}@${item.version}`;

/** The shipped item a project's reference names, retired or not, or undefined if this build has no such item. */
export const findItem = (kind: CatalogueKind, ref: string) => SHIPPED_CATALOGUE.items.find((item) => item.kind === kind && itemRef(item) === ref);

/**
 * Where the build serves a file an item names beside its own (`solid`, `thumbnail`), or undefined if the
 * build has no such file. The folder is the item file's, read from the index: code never spells a path.
 */
export function itemFileUrl(item: CatalogueItem, fileName: string): string | undefined {
  const entry = index.items.find((candidate) => candidate.kind === item.kind && candidate.id === item.id && candidate.version === item.version);
  return entry && besideUrls[entry.path.replace(/[^/]+$/, fileName)];
}
