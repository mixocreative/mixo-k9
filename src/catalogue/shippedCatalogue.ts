// The catalogue as shipped with this build: every item file under catalogue/, checked by loadCatalogue.
// Items are a few hundred bytes each, so they are bundled rather than fetched; breeds (megabytes) are fetched.
// The files an item names beside it (an ear's solid and thumbnail) are built as assets and fetched by URL.
// Trap: catalogue/index.json is generated before dev, build and test (`npm run gen:catalogue`) and not committed.
import index from '../../catalogue/index.json';
import { listForBreed, loadCatalogue, type BreedOffer, type CatalogueItem, type CatalogueKind, type IndexEntry } from './loadCatalogue';

const files = import.meta.glob('../../catalogue/*/*/*.json', { eager: true, import: 'default' });

const besideUrls = import.meta.glob<string>('../../catalogue/*/*/*.{glb,png}', { eager: true, query: '?url', import: 'default' });

export const SHIPPED_CATALOGUE = loadCatalogue(index.items as IndexEntry[], (path) => {
  const item = files[`../../catalogue/${path}`];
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
  const entry = (index.items as IndexEntry[]).find((candidate) => candidate.kind === item.kind && candidate.id === item.id && candidate.version === item.version);
  return entry && besideUrls[`../../catalogue/${entry.path.replace(/[^/]+$/, fileName)}`];
}
