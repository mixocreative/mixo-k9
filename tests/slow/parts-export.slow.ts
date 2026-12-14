// A dog wearing swapped parts, through the whole export (DECISIONS D-PARTS-1, D-PARTS-2): every released breed
// with every ear and tail part it is offered, standing, and with an erect ear and a curled tail (the two that
// differ most from a Labrador's own) in every pose and at both ends of the fit. Each must come out Printable, which also says one piece: a part that missed the body, or a hole
// its cap did not close, fails here. Run with `npm run test:slow`. Each row prints its label, time, voxel and size.
import { readFileSync } from 'node:fs';
import { describe, expect, test } from 'vitest';
import { readBreedMesh } from '../../src/assets/readBreedMesh';
import { listForBreed, loadCatalogue, type CatalogueItem, type IndexEntry } from '../../src/catalogue/loadCatalogue';
import { runExportPipeline } from '../../src/engine/export/runExportPipeline';
import { listFitControls, resolveMorphWeights } from '../../src/engine/fit/applyFit';
import { DEFAULT_TARGET_HEIGHT_MM, SDF_MAX_VOXELS_DESKTOP, SDF_MAX_VOXELS_PHONE } from '../../src/engine/limits';
import type { PoseDocument } from '../../src/engine/pose/composePose';
import { breedDirOf, breedsUnderTest } from './breedsUnderTest';

const readJson = (file: string) => JSON.parse(readFileSync(file, 'utf8'));
const readMesh = (file: string) => {
  const bytes = readFileSync(file);
  return readBreedMesh(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer);
};
// K9_CATALOGUE_ROOT: a test catalogue in place of catalogue/ (base v2's parts: `.tmp/dogbuild/v2/catalogue`).
const CATALOGUE = process.env.K9_CATALOGUE_ROOT ?? 'catalogue';
const index = readJson(`${CATALOGUE}/index.json`).items as IndexEntry[];
const catalogue = loadCatalogue(index, (path) => readJson(`${CATALOGUE}/${path}`));
const breeds = breedsUnderTest;
const EXPORT_TIMEOUT_MS = 120_000;

type PartItem = CatalogueItem & { solid: string; sides: string[] };
const readPart = async (item: PartItem) => {
  const folder = index.find((entry) => entry.kind === item.kind && entry.id === item.id && entry.version === item.version)!.path.replace(/[^/]+$/, '');
  return { mesh: await readMesh(`${CATALOGUE}/${folder}${item.solid}`), sides: item.sides };
};

describe.each(breeds)('%s', (id, entry) => {
  const dir = breedDirOf(id, entry);
  const manifest = readJson(`${dir}/manifest.json`);
  const offered = listForBreed(catalogue, manifest);
  const ears = offered.filter((item) => item.kind === 'ear') as PartItem[];
  const tails = offered.filter((item) => item.kind === 'tail') as PartItem[];
  const poses = offered.filter((item) => item.kind === 'pose');
  const detail = readMesh(`${dir}/detail.glb`);
  const ear = ears.find((item) => item.id === 'ear-erect') ?? ears[0];
  const tail = tails.find((item) => item.id === 'tail-curled') ?? tails[0];

  const shapeKeys: string[] = manifest.shapeKeys ?? [];
  const exportDog = async (name: string, pose: PoseDocument | null, parts: PartItem[], maxVoxels: number, fit: Record<string, number> = {}) => {
    const weights = resolveMorphWeights(shapeKeys, fit);
    const started = performance.now();
    const { report } = await runExportPipeline(await detail, {
      appVersion: '0.0.0',
      breed: { id, assetRevision: entry.live, topologyRevision: manifest.topologyRevision },
      fit,
      morphWeights: Object.fromEntries(shapeKeys.map((key, i) => [key, weights[i]])),
      pose,
      colour: { baseHex: null, lightness: 0, lighterBelly: true, pattern: null, paint: null },
      export: { printProfile: 'resin', format: 'stl', size: { kind: 'target', dimension: 'height', mm: DEFAULT_TARGET_HEIGHT_MM } },
    }, undefined, maxVoxels, await Promise.all(parts.map(readPart)));
    console.log(`${name} | ${report.label} ${report.failing.join(' ')} | ${((performance.now() - started) / 1000).toFixed(1)} s | ${report.rebuiltVoxelMm?.toFixed(2)} mm | ${report.triangleCount} triangles | ${report.sizeMm.map((mm) => mm.toFixed(1)).join(' × ')} mm`);
    expect(report.failing).toEqual([]);
    expect(report.label).toBe('printable');
    // A dog with a part is two surfaces until the rebuild joins them: an "exact" file would be the bug.
    expect(report.rebuiltVoxelMm).not.toBeNull();
  };

  test('the breed is offered ear and tail parts', () => {
    expect(ears.length).toBeGreaterThan(0);
    expect(tails.length).toBeGreaterThan(0);
  });

  test.each([...ears, ...tails].map((item) => [item.id, item] as const))('standing with %s, phone budget: Printable', async (partId, item) => {
    await exportDog(`stand | ${partId} | phone`, null, [item], SDF_MAX_VOXELS_PHONE);
  }, EXPORT_TIMEOUT_MS);

  // The part is carried by the skin it replaces, not by fitted joints: every slider at one end is where it
  // would come loose from the body or sink into it.
  test.each([-1, 1])('ear and tail swapped, every fit slider at %d, phone budget: Printable', async (end) => {
    const fit = Object.fromEntries(listFitControls(shapeKeys).map((control) => [control.id, end]));
    await exportDog(`stand | ${ear.id} + ${tail.id} | fit all ${end} | phone`, null, [ear, tail], SDF_MAX_VOXELS_PHONE, fit);
  }, EXPORT_TIMEOUT_MS);

  describe.each(poses.map((item) => [item.id, item.pose as PoseDocument] as const))('pose %s', (poseId, pose) => {
    test.each([['phone', SDF_MAX_VOXELS_PHONE], ['desktop', SDF_MAX_VOXELS_DESKTOP]] as const)('ear and tail swapped, %s budget: Printable', async (budget, maxVoxels) => {
      await exportDog(`${poseId} | ${ear.id} + ${tail.id} | ${budget}`, pose, [ear, tail], maxVoxels);
    }, EXPORT_TIMEOUT_MS);
  });
});
