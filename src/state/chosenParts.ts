// Loads the solids of the ear and tail parts a project wears (D-PARTS-1): reference in, parsed mesh out, each
// file fetched once. The viewport fits them to the preview mesh, the export sends their bytes to the worker.
import { readBreedMesh } from '../assets/readBreedMesh';
import { findItem, itemFileUrl } from '../catalogue/shippedCatalogue';
import type { CatalogueKind } from '../catalogue/loadCatalogue';
import type { MeshData } from '../contracts/meshData';

export interface LoadedPart {
  ref: string;
  /** The item's `sides`: L and R for an ear, centre for a tail. */
  sides: string[];
  glb: ArrayBuffer;
  mesh: MeshData;
}

const loading = new Map<string, Promise<LoadedPart>>();

async function loadPart(kind: CatalogueKind, ref: string): Promise<LoadedPart> {
  const item = findItem(kind, ref);
  const url = item && typeof item.solid === 'string' ? itemFileUrl(item, item.solid) : undefined;
  if (!item || !url) throw new Error(`no ${kind} part ${ref} in this build`);
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: ${response.status}`);
  const glb = await response.arrayBuffer();
  // slice: the reader may keep views of what it is given; `glb` goes to the export worker whole.
  return { ref, sides: Array.isArray(item.sides) ? (item.sides as string[]) : [], glb, mesh: await readBreedMesh(glb.slice(0)) };
}

/**
 * Input: a project's `parts` (kind to `id@version`). Output: the parts that could be loaded.
 * A part this build does not have (a project from a newer catalogue) or could not fetch is left out with a
 * console line, so the dog shows and exports with the breed's own ear or tail rather than not at all.
 */
export async function loadChosenParts(parts: Record<string, string>): Promise<LoadedPart[]> {
  const loaded = await Promise.all(Object.entries(parts).map(([kind, ref]) => {
    const key = `${kind} ${ref}`;
    if (!loading.has(key)) loading.set(key, loadPart(kind as CatalogueKind, ref));
    return loading.get(key)!.catch((error: unknown) => {
      console.error('[parts]', error);
      loading.delete(key); // a failed fetch is tried again the next time the part is asked for
      return null;
    });
  }));
  return loaded.filter((part) => part !== null);
}
