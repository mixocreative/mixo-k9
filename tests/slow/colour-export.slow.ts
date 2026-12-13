// A painted dog in every preset pose through the whole full-colour export (spec §07 step 8, DECISIONS
// D-COLOUR-1, D-SELF-2): the paint must be in the 3MF, on the place it was painted, also when the pose folds
// the dog and the file is a REBUILT solid whose vertices are all new. Slow (a rebuild is seconds):
// `npm run test:slow`. Each row prints what it measured.
import { readFileSync } from 'node:fs';
import { describe, expect, test } from 'vitest';
import { readBreedMesh } from '../../src/assets/readBreedMesh';
import { listForBreed, loadCatalogue, type IndexEntry } from '../../src/catalogue/loadCatalogue';
import { packPaint } from '../../src/engine/colour/paintLayer';
import { buildPointGrid, findNearest } from '../../src/engine/colour/pointGrid';
import { readThreeMf } from '../../src/engine/export/readThreeMf';
import { runExportPipeline } from '../../src/engine/export/runExportPipeline';
import { resolveMorphWeights } from '../../src/engine/fit/applyFit';
import { DEFAULT_TARGET_HEIGHT_MM, SDF_MAX_VOXELS_PHONE } from '../../src/engine/limits';
import type { PoseDocument } from '../../src/engine/pose/composePose';
import { resolveDogState } from '../../src/engine/resolveDogState';

const readJson = (file: string) => JSON.parse(readFileSync(file, 'utf8'));
const catalogue = loadCatalogue(readJson('catalogue/index.json').items as IndexEntry[], (path) => readJson(`catalogue/${path}`));
const breeds = Object.entries(readJson('breeds/breeds.json') as Record<string, { live: string }>);

/** The area of a mesh's triangles, and of those whose three corners all pass `marked`. */
function measureArea(positions: ArrayLike<number>, indices: ArrayLike<number>, marked: (corner: number, vertex: number) => boolean): { all: number; marked: number } {
  const area = { all: 0, marked: 0 };
  for (let t = 0; t < indices.length; t += 3) {
    const [a, b, c] = [indices[t] * 3, indices[t + 1] * 3, indices[t + 2] * 3];
    const [ux, uy, uz, vx, vy, vz] = [positions[b] - positions[a], positions[b + 1] - positions[a + 1], positions[b + 2] - positions[a + 2], positions[c] - positions[a], positions[c + 1] - positions[a + 1], positions[c + 2] - positions[a + 2]];
    const size = Math.hypot(uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx) / 2;
    area.all += size;
    if ([0, 1, 2].every((k) => marked(t + k, indices[t + k]))) area.marked += size;
  }
  return area;
}

describe.each(breeds)('%s', (id, entry) => {
  const dir = `breeds/${id}/${entry.live.slice(0, 12)}`;
  const manifest = readJson(`${dir}/manifest.json`);
  const shapeKeys: string[] = manifest.shapeKeys ?? [];
  const poses = listForBreed(catalogue, manifest).filter((item) => item.kind === 'pose');
  const bytes = readFileSync(`${dir}/detail.glb`);
  const detail = readBreedMesh(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer);

  test.each(poses.map((item) => [item.id, item.pose as PoseDocument] as const))('pose %s: a white saddle painted by hand is in the full-colour 3MF, on the back', async (poseId, pose) => {
    const mesh = await detail;
    const count = mesh.positions.length / 3;
    // The paint: white over the top of the back, a place with no nose, eye or pad to darken it.
    const axis = (n: number) => mesh.positions.filter((_, i) => i % 3 === n);
    const [top, tail, nose] = [Math.max(...axis(1)), Math.min(...axis(2)), Math.max(...axis(2))];
    const painted = Array.from({ length: count }, (_, vertex) => {
      const [y, z] = [mesh.positions[vertex * 3 + 1], (mesh.positions[vertex * 3 + 2] - tail) / (nose - tail)];
      return y > top * 0.6 && z > 0.3 && z < 0.6;
    });
    const dense = new Uint8Array(count * 4);
    painted.forEach((on, vertex) => { if (on) dense.fill(255, vertex * 4, vertex * 4 + 4); });

    const weights = resolveMorphWeights(shapeKeys, {});
    const output = await runExportPipeline(mesh, {
      appVersion: '0.0.0',
      breed: { id, assetRevision: entry.live, topologyRevision: manifest.topologyRevision },
      fit: {},
      morphWeights: Object.fromEntries(shapeKeys.map((name, i) => [name, weights[i]])),
      pose,
      // A dark coat, so the white is the paint and nothing else.
      colour: { baseHex: '#2a2826', lightness: 0, lighterBelly: false, pattern: null, paint: packPaint(dense, mesh.positions, manifest.topologyRevision) },
      export: { printProfile: 'fullColour', format: '3mf', size: { kind: 'target', dimension: 'height', mm: DEFAULT_TARGET_HEIGHT_MM } },
    }, undefined, SDF_MAX_VOXELS_PHONE);
    expect(output.report).toMatchObject({ label: 'printable', coloured: true });
    const file = readThreeMf(new Uint8Array(output.bytes));
    expect(file.cornerColours).toHaveLength(file.indices.length);
    const isWhite = (corner: number) => [1, 3, 5].every((at) => parseInt(file.cornerColours![corner].slice(at, at + 2), 16) > 200);

    // The same dog as the pipeline posed and scaled it: where the painted vertices are in the file's millimetres.
    const posed = resolveDogState(mesh, weights, pose).positions;
    const posedY = posed.filter((_, i) => i % 3 === 1);
    const mmPerM = DEFAULT_TARGET_HEIGHT_MM / (Math.max(...posedY) - Math.min(...posedY));
    const paintedMm = Float32Array.from(painted.flatMap((on, vertex) => (on ? [posed[vertex * 3] * mmPerM, posed[vertex * 3 + 1] * mmPerM, posed[vertex * 3 + 2] * mmPerM] : [])));

    // 1. As much of the dog is white in the file as was painted: the paint is neither lost nor spread.
    const source = measureArea(posed, mesh.indices, (_, vertex) => painted[vertex]);
    const written = measureArea(file.positions, file.indices, isWhite);
    const [paintedShare, whiteShare] = [source.marked / source.all, written.marked / written.all];
    // 2. Every white corner is where a painted vertex is: within the rebuild's voxel and a facet of the saddle's edge.
    const reachMm = (output.report.rebuiltVoxelMm ?? 0) * 2 + 2;
    const grid = buildPointGrid(paintedMm, reachMm);
    let astray = 0;
    file.indices.forEach((vertex, corner) => {
      if (isWhite(corner) && findNearest(grid, file.positions[vertex * 3], file.positions[vertex * 3 + 1], file.positions[vertex * 3 + 2], reachMm) < 0) astray++;
    });
    console.log(`${poseId} | ${output.report.rebuiltVoxelMm === null ? 'exact' : `rebuilt at ${output.report.rebuiltVoxelMm.toFixed(2)} mm`} | painted ${(paintedShare * 100).toFixed(1)} % of the skin, white ${(whiteShare * 100).toFixed(1)} % of the file | ${astray} white corners astray`);
    expect(whiteShare / paintedShare).toBeGreaterThan(0.75);
    expect(whiteShare / paintedShare).toBeLessThan(1.25);
    expect(astray).toBe(0);
  }, 120_000);
});
