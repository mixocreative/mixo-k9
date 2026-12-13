// Every preset pose of every released breed through the whole export (spec §07, R23, DECISIONS D-SELF-2):
// each must come out Printable. Slow (a rebuild is seconds), so it is not in `npm test`: run it with
// `npm run test:slow`; `npm run deploy` does.
// Each pose is exported at the default fit, with every fit slider at its low end, with every one at its high
// end, and at TWO single-slider corners. The single corners are dealt out in turn: twenty poses take forty,
// and the draft Labrador's fifteen sliders have thirty, so every slider end is exported in at least one pose.
// It is a sample, not the full grid: twenty poses at all thirty-three corners is over an hour (the four first
// poses ran the full grid until 2026-12-14, when there were three sliders).
// Those rows run on the phone's voxel budget, the coarser and harder one; the default dog in every fourth
// pose runs on the desktop's too (17 s a row). Each row prints its label, time and voxel, the table
// calibration/ quotes.
import { readFileSync } from 'node:fs';
import { describe, expect, test } from 'vitest';
import { readBreedMesh } from '../../src/assets/readBreedMesh';
import { listForBreed, loadCatalogue, type IndexEntry } from '../../src/catalogue/loadCatalogue';
import { runExportPipeline } from '../../src/engine/export/runExportPipeline';
import { listFitControls, resolveMorphWeights } from '../../src/engine/fit/applyFit';
import { DEFAULT_TARGET_HEIGHT_MM, SDF_MAX_VOXELS_DESKTOP, SDF_MAX_VOXELS_PHONE } from '../../src/engine/limits';
import type { PoseDocument } from '../../src/engine/pose/composePose';

const readJson = (file: string) => JSON.parse(readFileSync(file, 'utf8'));
const catalogue = loadCatalogue(readJson('catalogue/index.json').items as IndexEntry[], (path) => readJson(`catalogue/${path}`));
const breeds = Object.entries(readJson('breeds/breeds.json') as Record<string, { live: string }>);
const EXPORT_TIMEOUT_MS = 120_000;
/** One pose in this many also exports on the desktop's budget. */
const DESKTOP_EVERY = 4;

describe.each(breeds)('%s', (id, entry) => {
  const dir = `breeds/${id}/${entry.live.slice(0, 12)}`;
  const manifest = readJson(`${dir}/manifest.json`);
  const shapeKeys: string[] = manifest.shapeKeys ?? [];
  const controls = listFitControls(shapeKeys).map((control) => control.id);
  type Corner = [string, Record<string, number>];
  // A corner is one slider at an end with the rest in the middle, or every slider at the same end.
  const singleCorners = controls.flatMap((control) => [-1, 1].map((end): Corner => [`${control} ${end}`, { [control]: end }]));
  const allCorners = [-1, 1].map((end): Corner => [`all ${end}`, Object.fromEntries(controls.map((control) => [control, end]))]);
  /** The corners one pose is exported at: the default, two single corners (the next two in turn), both all-slider ends. */
  const cornersOf = (poseIndex: number): Corner[] => [
    ['default', {}],
    ...[0, 1].flatMap((nth) => singleCorners.slice((poseIndex * 2 + nth) % (singleCorners.length || 1)).slice(0, 1)),
    ...allCorners,
  ];
  const poses = listForBreed(catalogue, manifest).filter((item) => item.kind === 'pose');
  const bytes = readFileSync(`${dir}/detail.glb`);
  const detail = readBreedMesh(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer);

  const exportDog = async (pose: PoseDocument, fit: Record<string, number>, maxVoxels: number) => {
    const weights = resolveMorphWeights(shapeKeys, fit);
    const started = performance.now();
    const { report } = await runExportPipeline(await detail, {
      appVersion: '0.0.0',
      breed: { id, assetRevision: entry.live, topologyRevision: manifest.topologyRevision },
      fit,
      morphWeights: Object.fromEntries(shapeKeys.map((name, i) => [name, weights[i]])),
      pose,
      colour: { baseHex: null, lightness: 0, lighterBelly: true, pattern: null, paint: null },
      export: { printProfile: 'resin', format: 'stl', size: { kind: 'target', dimension: 'height', mm: DEFAULT_TARGET_HEIGHT_MM } },
    }, undefined, maxVoxels);
    return { report, seconds: (performance.now() - started) / 1000 };
  };
  const row = (name: string, { report, seconds }: Awaited<ReturnType<typeof exportDog>>) =>
    console.log(`${name} | ${report.label} ${report.failing.join(' ')} | ${seconds.toFixed(1)} s | ${report.rebuiltVoxelMm === null ? 'exact' : `${report.rebuiltVoxelMm.toFixed(2)} mm`} | ${report.triangleCount} triangles`);

  describe.each(poses.map((item, index) => [item.id, item.pose as PoseDocument, cornersOf(index), index % DESKTOP_EVERY === 0] as const))('pose %s', (poseId, pose, corners, onDesktop) => {
    test.each(corners)('fit %s, phone budget: Printable', async (corner, fit) => {
      const result = await exportDog(pose, fit, SDF_MAX_VOXELS_PHONE);
      row(`${poseId} | ${corner} | phone`, result);
      expect(result.report.failing).toEqual([]);
      expect(result.report.label).toBe('printable');
    }, EXPORT_TIMEOUT_MS);

    test.runIf(onDesktop)('default fit, desktop budget: Printable', async () => {
      const result = await exportDog(pose, {}, SDF_MAX_VOXELS_DESKTOP);
      row(`${poseId} | default | desktop`, result);
      expect(result.report.failing).toEqual([]);
      expect(result.report.label).toBe('printable');
    }, EXPORT_TIMEOUT_MS);
  });
});
