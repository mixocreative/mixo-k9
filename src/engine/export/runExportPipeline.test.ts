import { expect, test } from 'vitest';
import type { ExportSnapshot } from '../../contracts/exportSnapshot';
import { boundsTolMm } from '../limits';
import { quatFromAxisDeg } from '../math3d';
import { makeTestRig } from '../testRig';
import { runExportPipeline } from './runExportPipeline';
import type { PrintSize } from './scale';
import { makeFoldedTube } from './testMeshes';

type Snapshot = Omit<ExportSnapshot, 'detailGlb' | 'parts'>;
const snapshot = (size: PrintSize, change: Partial<Snapshot> = {}): Snapshot => ({
  appVersion: '0.0.0',
  breed: { id: 'test-rig', assetRevision: 'a'.repeat(64), topologyRevision: 'b'.repeat(64) },
  fit: {},
  morphWeights: {},
  pose: null,
  colour: { baseHex: null, lightness: 0, lighterBelly: true, pattern: null, paint: null },
  export: { printProfile: 'resin', format: 'stl', size },
  ...change,
});
const HEIGHT_80: PrintSize = { kind: 'target', dimension: 'height', mm: 80 };

test('a standing rig exports a Printable STL at the target height', async () => {
  const phases: string[] = [];
  const output = await runExportPipeline(makeTestRig(), snapshot(HEIGHT_80), (phase) => phases.push(phase));
  expect(output.report.label).toBe('printable');
  expect(output.report.failing).toEqual([]);
  expect(Math.abs(output.report.sizeMm[1] - 80)).toBeLessThanOrEqual(boundsTolMm(80));
  // The 0.2 × 1 × 0.2 m box keeps its proportions.
  expect(output.report.sizeMm[0]).toBeCloseTo(16, 3);
  expect(output.extension).toBe('stl');
  // Exact: the rig's own twelve triangles, not a rebuild of them.
  expect(output.bytes.byteLength).toBe(84 + 50 * 12);
  expect(output.report.rebuiltVoxelMm).toBeNull();
  expect(phases).toEqual(['shape', 'write', 'check']);
});

test('a mesh that passes through itself is rebuilt as one solid, and the report says at what voxel', async () => {
  const tube = makeFoldedTube(0.1);
  const count = tube.positions.length / 3;
  // The folded tube on the rig's skeleton, every vertex on the first joint: it is posed by nothing.
  const folded = { ...makeTestRig(), ...tube, joints: new Uint16Array(count * 4), weights: Float32Array.from({ length: count * 4 }, (_, i) => (i % 4 === 0 ? 1 : 0)), morphs: [] };
  const phases: string[] = [];
  const maxVoxels = 200_000;
  const { report, bytes } = await runExportPipeline(folded, snapshot(HEIGHT_80), (phase) => phases.push(phase), maxVoxels);
  expect(phases).toEqual(['shape', 'write', 'check', 'rebuild']);
  expect(report.failing).toEqual([]);
  expect(report.label).toBe('printable');
  expect(report.rebuiltVoxelMm).toBeGreaterThan(0);
  // The size asked for survives the rebuild to within the voxel, and the file is the rebuilt mesh.
  expect(Math.abs(report.sizeMm[1] - 80)).toBeLessThan(report.rebuiltVoxelMm!);
  expect(bytes.byteLength).toBe(84 + 50 * report.triangleCount);
  expect(report.triangleCount).toBeGreaterThan(tube.indices.length / 3);
});

test('a mesh with a hole is never rebuilt: it is Failed for the hole', async () => {
  const tube = makeFoldedTube(0.1);
  const count = tube.positions.length / 3;
  const open = { ...makeTestRig(), positions: tube.positions, indices: tube.indices.slice(3), joints: new Uint16Array(count * 4), weights: Float32Array.from({ length: count * 4 }, (_, i) => (i % 4 === 0 ? 1 : 0)), morphs: [] };
  const { report } = await runExportPipeline(open, snapshot(HEIGHT_80));
  expect(report.rebuiltVoxelMm).toBeNull();
  expect(report.failing).toEqual(['SOLID-OPEN', 'SOLID-SELFINT']);
});

test('the scale is fixed from the POSED and fitted body (D-SCALE-1)', async () => {
  // Fitted tall (1.5 m) and tipped flat on its side: the height the target is measured on is the box's 0.2 m depth.
  const posed = snapshot(HEIGHT_80, {
    morphWeights: { 'fit.tall.max': 1 },
    pose: { schemaVersion: '0.1.0', rigVersion: '0.1.0', overrides: { hip: { fkDelta: quatFromAxisDeg([1, 0, 0], 90) } } },
  });
  const { sizeMm } = (await runExportPipeline(makeTestRig(), posed)).report;
  expect(sizeMm[1]).toBeCloseTo(80, 2);
  expect(sizeMm[2]).toBeCloseTo(600, 1); // 1.5 m of length at the same scale (80 mm per 0.2 m)
});

test('a ratio scales life size, and morph weights are found by name', async () => {
  const { sizeMm } = (await runExportPipeline(makeTestRig(), snapshot({ kind: 'ratio', oneTo: 10 }, { morphWeights: { 'fit.tall.min': 1, 'no.such.morph': 1 } }))).report;
  expect(sizeMm[1]).toBeCloseTo(75, 3);
});

test('a mesh with a hole is Failed with the reason, and still reports its size', async () => {
  const rig = makeTestRig();
  rig.indices = rig.indices.slice(3); // one triangle gone
  const { report } = await runExportPipeline(rig, snapshot(HEIGHT_80));
  expect(report.label).toBe('failed');
  expect(report.failing).toContain('SOLID-OPEN');
  expect(report.sizeMm[1]).toBeCloseTo(80, 2);
});

test('3MF is written from the same checked mesh', async () => {
  const output = await runExportPipeline(makeTestRig(), snapshot(HEIGHT_80, { export: { printProfile: 'fdm', format: '3mf', size: HEIGHT_80 } }));
  expect(output.extension).toBe('3mf');
  expect(output.report.label).toBe('printable');
  expect(new TextDecoder().decode(output.bytes.slice(0, 2))).toBe('PK'); // a zip
});

test('a size that cannot be made throws RangeError, which the worker reports as EXPORT-SIZE', async () => {
  await expect(runExportPipeline(makeTestRig(), snapshot({ kind: 'ratio', oneTo: 0 }))).rejects.toThrow(RangeError);
  await expect(runExportPipeline(makeTestRig(), snapshot({ kind: 'target', dimension: 'height', mm: 0 }))).rejects.toThrow(RangeError);
});

test('a snapshot survives the copy postMessage makes and exports the same file', async () => {
  const before = snapshot(HEIGHT_80, { fit: { 'fit.tall': 0.5 }, morphWeights: { 'fit.tall.max': 0.5 }, pose: { schemaVersion: '0.1.0', rigVersion: '0.1.0', layers: ['a-preset@1'], controls: { headTurn: 0.2 } } });
  const after = structuredClone(before);
  expect(after).toEqual(before);
  expect(new Uint8Array((await runExportPipeline(makeTestRig(), after)).bytes)).toEqual(new Uint8Array((await runExportPipeline(makeTestRig(), before)).bytes));
});
