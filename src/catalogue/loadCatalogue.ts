// Loads the catalogue: checks each item on its own, and lists the items a breed can use (spec §01 Extension points).
// One bad item is left out with a diagnostic and the rest load (rule 6). Code never names an item (rule 3):
// everything here works on whatever the index lists.
// shortcut: nothing serves catalogue/ to the browser yet; the stage that first lists items (Gate B) fetches the
// index and the item files and passes them in. Until then only tests call this.
import { validateSchema } from '../assets/validateSchema';

export type CatalogueKind = 'pose' | 'colour' | 'markings' | 'pattern' | 'collar';

/** One line of the generated catalogue/index.json. */
export interface IndexEntry { kind: CatalogueKind; id: string; version: number; path: string }

/** What an item needs from a breed; a breed lacking any of it does not list the item (rule 4). */
export interface Needs { bones?: string[]; capabilities?: string[]; regions?: string[] }

/** The fields every item has. The rest is its kind's payload, kept as loaded. */
export interface CatalogueItem {
  kind: CatalogueKind;
  id: string;
  version: number;
  name: { en: string; 'zh-Hant'?: string; ja?: string };
  /** Hidden from lists, still loaded for the projects that use it (rule 1). */
  retired?: boolean;
  needs?: Needs;
  [payload: string]: unknown;
}

/** Why an item was left out. Codes are stable: CAT-READ (unreadable), CAT-SCHEMA (wrong shape), CAT-PATH (says it is another item than its path). */
export interface CatalogueDiagnostic { path: string; code: 'CAT-READ' | 'CAT-SCHEMA' | 'CAT-PATH'; detail: string }

export interface Catalogue { items: CatalogueItem[]; diagnostics: CatalogueDiagnostic[] }

/** The parts of a breed manifest that items are matched against. */
export interface BreedOffer { boneMap?: Record<string, unknown>; capabilities?: string[]; regions?: string[] }

/**
 * Inputs: the index entries and a function that returns one item file's parsed JSON (it may throw).
 * Output: the items that passed, and one diagnostic per item that did not. No side effects.
 * Trap: an item is trusted for what its PATH says it is. A file whose kind, id or version differ from its path
 * is refused, or a reference like `sit@1` could load something else.
 */
export function loadCatalogue(index: readonly IndexEntry[], readItem: (path: string) => unknown): Catalogue {
  const catalogue: Catalogue = { items: [], diagnostics: [] };
  for (const entry of index) {
    const refuse = (code: CatalogueDiagnostic['code'], detail: string) => catalogue.diagnostics.push({ path: entry.path, code, detail });
    let raw: unknown;
    try { raw = readItem(entry.path); } catch (error) { refuse('CAT-READ', String(error)); continue; }
    const wrongShape = validateSchema(`catalogue-${entry.kind}.schema.json`, raw);
    if (wrongShape) { refuse('CAT-SCHEMA', wrongShape); continue; }
    const item = raw as CatalogueItem;
    if (item.kind !== entry.kind || item.id !== entry.id || item.version !== entry.version) {
      refuse('CAT-PATH', `the file says ${item.kind} ${item.id}@${item.version}`);
      continue;
    }
    catalogue.items.push(item);
  }
  return catalogue;
}

/** The items to list for a breed: not retired, and everything they need is something the breed has. */
export function listForBreed(catalogue: Catalogue, breed: BreedOffer): CatalogueItem[] {
  const has = (needed: string[] | undefined, offered: string[]) => (needed ?? []).every((id) => offered.includes(id));
  return catalogue.items.filter((item) =>
    !item.retired
    && has(item.needs?.bones, Object.keys(breed.boneMap ?? {}))
    && has(item.needs?.capabilities, breed.capabilities ?? [])
    && has(item.needs?.regions, breed.regions ?? []));
}
