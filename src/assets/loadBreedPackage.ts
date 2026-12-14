// Fetches breed packages (the AssetRegistry of spec §01, §08A): the live index, a breed's manifest, its files.
// Nothing is trusted until it is checked: the index and manifest against their schemas, the manifest's bytes
// against the revision the index names, each file's bytes against the manifest (spec §08).
// Code never names a breed or a revision: a re-packaged breed is a new `live` in breeds.json and nothing here.
import { validateSchema } from './validateSchema';

/** One breed of breeds/breeds.json, with its id. */
export interface BreedIndexEntry { id: string; title: string; live: string; rigVersion: string; lookVersion: string; retired: boolean }

/** The manifest fields the app reads (schemas/manifest.schema.json has them all). */
export interface BreedManifest {
  id: string;
  name: { en: string };
  rigVersion: string;
  lookVersion: string;
  topologyRevision: string;
  boneMap?: Record<string, string>;
  shapeKeys?: string[];
  capabilities?: string[];
  regions?: string[];
  coatColours?: string[];
  lighterBellyDefault?: boolean;
  /** Catalogue kind (`ear`, `tail`) to the id of the part a new dog of this breed starts with. */
  defaultParts?: Record<string, string>;
  files: { path: string; sha256: string }[];
}

export interface BreedPackage {
  id: string;
  /** The full sha256 of the manifest: the "model version" a project is saved with. */
  assetRevision: string;
  manifest: BreedManifest;
  /** Where the package's files are served, ending in a slash. Immutable: the revision is in the path. */
  dirUrl: string;
}

/** Why a breed did not load. Codes are stable (spec §08A `BreedLoadResult`). */
export class BreedLoadError extends Error {
  constructor(readonly code: 'notFound' | 'hashMismatch' | 'schema', detail: string) {
    super(`BREED-${code}: ${detail}`);
  }
}

async function fetchBytes(url: string, init?: RequestInit): Promise<ArrayBuffer> {
  const response = await fetch(url, init).catch(() => null);
  if (!response?.ok) throw new BreedLoadError('notFound', url);
  return response.arrayBuffer();
}

async function sha256Hex(bytes: ArrayBuffer): Promise<string> {
  return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), (byte) => byte.toString(16).padStart(2, '0')).join('');
}

const parseJson = (bytes: ArrayBuffer): unknown => JSON.parse(new TextDecoder().decode(bytes));

/**
 * Input: the site's base URL (ends in a slash). Output: every breed of the live index, retired ones included.
 * Trap: fetched `no-store`. breeds.json is the one mutable file of breeds/; a cached copy would keep naming a
 * revision after a new one went live (spec §01 Deployment).
 */
export async function fetchBreedsIndex(baseUrl: string): Promise<BreedIndexEntry[]> {
  const index = parseJson(await fetchBytes(`${baseUrl}breeds/breeds.json`, { cache: 'no-store' }));
  const wrongShape = validateSchema('breeds-index.schema.json', index);
  if (wrongShape) throw new BreedLoadError('schema', `breeds.json: ${wrongShape}`);
  return Object.entries(index as Record<string, Omit<BreedIndexEntry, 'id'>>).map(([id, entry]) => ({ ...entry, id, title: entry.title ?? id, retired: entry.retired ?? false }));
}

/** Input: the base URL and an index entry. Output: the breed's live package, manifest checked. Fetches the manifest only. */
export async function fetchBreedPackage(baseUrl: string, entry: BreedIndexEntry): Promise<BreedPackage> {
  // The folder is the first 12 hex characters of the manifest's sha256 (breeds/README.md).
  const dirUrl = `${baseUrl}breeds/${entry.id}/${entry.live.slice(0, 12)}/`;
  const bytes = await fetchBytes(`${dirUrl}manifest.json`);
  if ((await sha256Hex(bytes)) !== entry.live) throw new BreedLoadError('hashMismatch', `${entry.id} manifest.json`);
  const manifest = parseJson(bytes);
  const wrongShape = validateSchema('manifest.schema.json', manifest);
  if (wrongShape) throw new BreedLoadError('schema', `${entry.id} manifest.json: ${wrongShape}`);
  return { id: entry.id, assetRevision: entry.live, manifest: manifest as BreedManifest, dirUrl };
}

/** Input: a package and the path of one of its files. Output: the file's bytes, hash-checked against the manifest. */
export async function fetchPackageFile(breed: BreedPackage, path: string): Promise<ArrayBuffer> {
  const file = breed.manifest.files.find((candidate) => candidate.path === path);
  if (!file) throw new BreedLoadError('notFound', `${breed.id} has no ${path}`);
  const bytes = await fetchBytes(`${breed.dirUrl}${path}`);
  if ((await sha256Hex(bytes)) !== file.sha256) throw new BreedLoadError('hashMismatch', `${breed.id} ${path}`);
  return bytes;
}
