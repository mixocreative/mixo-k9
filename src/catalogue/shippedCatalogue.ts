// The catalogue as shipped with this build: every item file under catalogue/, checked by loadCatalogue.
// Items are a few hundred bytes each, so they are bundled rather than fetched; breeds (megabytes) are fetched.
// Trap: catalogue/index.json is generated before dev, build and test (`npm run gen:catalogue`) and not committed.
import index from '../../catalogue/index.json';
import { listForBreed, loadCatalogue, type BreedOffer, type CatalogueItem, type CatalogueKind, type IndexEntry } from './loadCatalogue';

const files = import.meta.glob('../../catalogue/*/*/*.json', { eager: true, import: 'default' });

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
