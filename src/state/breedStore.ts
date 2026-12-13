// Holds the breeds the site offers and the one that is loaded: its package, its preview mesh for the viewport
// and for finding the floor, and, once it has arrived behind them, its detail mesh, which the coat is painted on. Not saved; rebuilt on every page load (spec §11 "State ownership": loaded packages).
import { create } from 'zustand';
import { fetchBreedPackage, fetchBreedsIndex, fetchPackageFile, type BreedIndexEntry, type BreedPackage } from '../assets/loadBreedPackage';
import { readBreedMesh } from '../assets/readBreedMesh';
import type { MeshData } from '../contracts/meshData';

/** The file names every package carries (tools/k9/package.ts writes them). */
const PREVIEW_FILE = 'preview.glb';
export const DETAIL_FILE = 'detail.glb';

export interface LoadedBreed {
  breed: BreedPackage;
  /** The preview LOD's bytes, for the viewport, and the same mesh parsed, for the evaluator. */
  previewGlb: ArrayBuffer;
  previewMesh: MeshData;
  /**
   * The detail mesh, bytes and parsed: null until it has loaded, which starts as soon as the preview is on
   * show. The coat's pattern and paint live on ITS vertices (DECISIONS D-COLOUR-1), so the viewport shows it
   * in place of the preview once it is here, and the export makes its file from the same mesh.
   */
  detail: { glb: ArrayBuffer; mesh: MeshData } | null;
}

export interface BreedState {
  /** Breeds a person can pick: the live index without retired ones. */
  breeds: BreedIndexEntry[];
  status: 'loading' | 'ready' | 'failed';
  loaded: LoadedBreed | null;
}

export const useBreeds = create<BreedState>(() => ({ breeds: [], status: 'loading', loaded: null }));

const BASE_URL = import.meta.env.BASE_URL;
let loadNumber = 0;

/** Fetches the live index. Output: the breeds a person can pick. On failure the status says so and the list is empty. */
export async function loadBreedList(): Promise<BreedIndexEntry[]> {
  try {
    const breeds = (await fetchBreedsIndex(BASE_URL)).filter((entry) => !entry.retired);
    useBreeds.setState({ breeds });
    return breeds;
  } catch (error) {
    console.error('[breed]', error);
    useBreeds.setState({ status: 'failed' });
    return [];
  }
}

/**
 * Fetches and parses the detail mesh of the breed that has just loaded, and adds it to the store if that breed
 * is still the one loaded. A failure leaves the preview on show: the dog can be fitted, posed and exported
 * (the export fetches its own copy and reports its own failure); only the pattern and paint wait.
 */
async function loadDetail(loaded: LoadedBreed): Promise<void> {
  try {
    const glb = await fetchPackageFile(loaded.breed, DETAIL_FILE);
    const mesh = await readBreedMesh(glb);
    if (useBreeds.getState().loaded === loaded) useBreeds.setState({ loaded: { ...loaded, detail: { glb, mesh } } });
  } catch (error) {
    console.error('[breed] detail mesh', error);
  }
}

/**
 * Loads a breed's live package and preview mesh. Output: the loaded breed, or null if it failed or a newer
 * load overtook it. A failed load keeps the breed that was loaded before (spec §08A): only `status` changes.
 */
export async function loadBreed(id: string): Promise<LoadedBreed | null> {
  const mine = ++loadNumber;
  const entry = useBreeds.getState().breeds.find((candidate) => candidate.id === id);
  useBreeds.setState({ status: 'loading' });
  try {
    if (!entry) throw new Error(`no breed ${id} in breeds.json`);
    const breed = await fetchBreedPackage(BASE_URL, entry);
    const previewGlb = await fetchPackageFile(breed, PREVIEW_FILE);
    const loaded: LoadedBreed = { breed, previewGlb, previewMesh: await readBreedMesh(previewGlb), detail: null };
    if (mine !== loadNumber) return null;
    useBreeds.setState({ status: 'ready', loaded });
    void loadDetail(loaded);
    return loaded;
  } catch (error) {
    console.error('[breed]', error);
    if (mine === loadNumber) useBreeds.setState({ status: 'failed' });
    return null;
  }
}
