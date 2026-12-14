// Starts the app's data once per page load: the breed list, the autosaved project if there is one, the breed
// it is on (or the first breed offered), then autosave and the export job's tie to its stage.
import { readAutosave, startAutosave } from './autosave';
import type { CatalogueKind } from '../catalogue/loadCatalogue';
import { itemRef, listItems } from '../catalogue/shippedCatalogue';
import { loadBreed, loadBreedList } from './breedStore';
import { followExportStage } from './exportJob';
import { openProject, switchBreed, useProject } from './projectStore';

let started = false;

/**
 * Loads a breed and puts the project on it. Output: true if it loaded. A failed load changes nothing
 * (spec §08A: a breed switch commits only after its load succeeds).
 */
export async function chooseBreed(id: string): Promise<boolean> {
  const loaded = await loadBreed(id);
  if (!loaded) return false;
  const { breed } = loaded;
  // The manifest names its default parts by id; the project stores `id@version` of the shipped item. A part
  // this build does not ship, or that the breed has no bones for, is left out: the breed's own shows instead.
  const defaultParts = Object.fromEntries(Object.entries(breed.manifest.defaultParts ?? {}).flatMap(([kind, id]) => {
    const item = listItems(kind as CatalogueKind, breed.manifest).find((candidate) => candidate.id === id);
    return item ? [[kind, itemRef(item)]] : [];
  }));
  switchBreed(
    { id: breed.id, assetRevision: breed.assetRevision, topologyRevision: breed.manifest.topologyRevision, rigVersion: breed.manifest.rigVersion, lookVersion: breed.manifest.lookVersion },
    breed.manifest.lighterBellyDefault ?? true,
    defaultParts,
  );
  return true;
}

/** Idempotent: React's StrictMode runs the shell's first effect twice in development. */
export async function startApp(): Promise<void> {
  if (started) return;
  started = true;
  followExportStage();
  const breeds = await loadBreedList();
  const saved = readAutosave();
  // An autosave on a breed the site no longer offers is left alone, and the first breed is shown instead.
  if (saved && breeds.some((breed) => breed.id === saved.breed.id)) openProject(saved);
  const id = useProject.getState().breed?.id ?? breeds[0]?.id;
  if (id) await chooseBreed(id);
  startAutosave();
}
