import { expect, test } from 'vitest';
import type { ExportSnapshot } from '../../contracts/exportSnapshot';
import { boundsTolMm } from '../limits';
import { quatFromAxisDeg } from '../math3d';
import { makeTestRig } from '../testRig';
import { runExportPipeline } from './runExportPipeline';
import type { PrintSize } from './scale';

type Snapshot = Omit<ExportSnapshot, 'detailGlb'>;
const snapshot = (size: PrintSize, change: Partial<Snapshot> = {}): Snapshot => ({
  appVersion: '0.0.0',
  breed: { id: 'test-rig', assetRevision: 'a'.repeat(64) },
  fit: {},
  morphWeights: {},
  pose: null,
  colour: { baseHex: null, lightness: 0, lighterBelly: true },
  export: { printProfile: 'resin', format: 'stl', size },
  ...change,
});
const HEIGHT_80: PrintSize = { kind: 'target', dimension: 'height', mm: 80 };

test('a standing rig exports a Printable STL at the target height', () => {
  const phases: string[] = [];
  const output = runExportPipeline(makeTestRig(), snapshot(HEIGHT_80), (phase) => phases.push(phase));
  expect(output.report.label).toBe('printable');
  expect(output.report.failing).toEqual([]);
  expect(Math.abs(output.report.sizeMm[1] - 80)).toBeLessThanOrEqual(boundsTolMm(80));
  // The 0.2 × 1 × 0.2 m box keeps its proportions.
  expect(output.report.sizeMm[0]).toBeCloseTo(16, 3);
  expect(output.extension).toBe('stl');
  expect(output.bytes.byteLength).toBe(84 + 50 * 12);
  expect(phases).toEqual(['shape', 'write', 'check']);
});

test('the scale is fixed from the POSED and fitted body (D-SCALE-1)', () => {
  // Fitted tall (1.5 m) and tipped flat on its side: the height the target is measured on is the box's 0.2 m depth.
  const posed = snapshot(HEIGHT_80, {
    morphWeights: { 'fit.tall.max': 1 },
    pose: { schemaVersion: '0.1.0', rigVersion: '0.1.0', overrides: { hip: { fkDelta: quatFromAxisDeg([1, 0, 0], 90) } } },
  });
  const { sizeMm } = runExportPipeline(makeTestRig(), posed).report;
  expect(sizeMm[1]).toBeCloseTo(80, 2);
  expect(sizeMm[2]).toBeCloseTo(600, 1); // 1.5 m of length at the same scale (80 mm per 0.2 m)
});

test('a ratio scales life size, and morph weights are found by name', () => {
  const { sizeMm } = runExportPipeline(makeTestRig(), snapshot({ kind: 'ratio', oneTo: 10 }, { morphWeights: { 'fit.tall.min': 1, 'no.such.morph': 1 } })).report;
  expect(sizeMm[1]).toBeCloseTo(75, 3);
});

test('a mesh with a hole is Failed with the reason, and still reports its size', () => {
  const rig = makeTestRig();
  rig.indices = rig.indices.slice(3); // one triangle gone
  const { report } = runExportPipeline(rig, snapshot(HEIGHT_80));
  expect(report.label).toBe('failed');
  expect(report.failing).toContain('SOLID-OPEN');
  expect(report.sizeMm[1]).toBeCloseTo(80, 2);
});

test('3MF is written from the same checked mesh', () => {
  const output = runExportPipeline(makeTestRig(), snapshot(HEIGHT_80, { export: { printProfile: 'fdm', format: '3mf', size: HEIGHT_80 } }));
  expect(output.extension).toBe('3mf');
  expect(output.report.label).toBe('printable');
  expect(new TextDecoder().decode(output.bytes.slice(0, 2))).toBe('PK'); // a zip
});

test('a size that cannot be made throws RangeError, which the worker reports as EXPORT-SIZE', () => {
  expect(() => runExportPipeline(makeTestRig(), snapshot({ kind: 'ratio', oneTo: 0 }))).toThrow(RangeError);
  expect(() => runExportPipeline(makeTestRig(), snapshot({ kind: 'target', dimension: 'height', mm: 0 }))).toThrow(RangeError);
});

test('a snapshot survives the copy postMessage makes and exports the same file', () => {
  const before = snapshot(HEIGHT_80, { fit: { 'fit.tall': 0.5 }, morphWeights: { 'fit.tall.max': 0.5 }, pose: { schemaVersion: '0.1.0', rigVersion: '0.1.0', layers: ['a-preset@1'], controls: { headTurn: 0.2 } } });
  const after = structuredClone(before);
  expect(after).toEqual(before);
  expect(new Uint8Array(runExportPipeline(makeTestRig(), after).bytes)).toEqual(new Uint8Array(runExportPipeline(makeTestRig(), before).bytes));
});
