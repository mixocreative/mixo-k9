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
import { breedDirOf, breedsUnderTest } from './breedsUnderTest';

const readJson = (file: string) => JSON.parse(readFileSync(file, 'utf8'));
const catalogue = loadCatalogue(readJson('catalogue/index.json').items as IndexEntry[], (path) => readJson(`catalogue/${path}`));
const breeds = breedsUnderTest;

/**
 * The most the white area in the file may be of the area painted. An honest transfer measures 1.00 on a dog
 * that is not rebuilt and up to 1.09 on a rebuilt one (the Pomeranian, a small saddle on a rough coat).
 * What it catches: paint spread about a millimetre past the saddle's edge, at this print size. Tried
 * 2026-12-14 with transferColours broken on purpose (the lightest corner of the nearest triangle, one ring of
 * spread): the Pomeranian's rows failed here at 1.26 to 1.27.
 * Trap: one ring on a smooth breed is only 1.07 to 1.11 and passes; this is not a test of the last half
 * millimetre. Paint that lands further off than that is the astray count's to catch, and it has caught one:
 * the greyhound's dark shoulder taking the saddle's white from 3 mm away (transferColour.ts, the stretched-skin trap).
 */
const WHITE_AREA_MOST = 1.15;

/**
 * Points on the painted skin, in millimetres, no two neighbours further apart than `spacingMm` along a
 * triangle's edges: the painted surface as a point cloud. Painted is where the paint, blended across a triangle
 * from its corners as the export blends it, is at least half: the whole of a triangle with three painted
 * corners, the painted side of one at the saddle's edge.
 */
function samplePaintedSkin(positions: ArrayLike<number>, indices: ArrayLike<number>, painted: boolean[], mmPerM: number, spacingMm: number): Float32Array {
  const points: number[] = [];
  for (let t = 0; t < indices.length; t += 3) {
    const on = [0, 1, 2].map((k) => (painted[indices[t + k]] ? 1 : 0));
    if (on[0] + on[1] + on[2] === 0) continue;
    const [a, b, c] = [0, 1, 2].map((k) => [0, 1, 2].map((axis) => positions[indices[t + k] * 3 + axis] * mmPerM));
    const longest = Math.max(Math.hypot(...b.map((v, i) => v - a[i])), Math.hypot(...c.map((v, i) => v - a[i])), Math.hypot(...c.map((v, i) => v - b[i])));
    const steps = Math.max(1, Math.ceil(longest / spacingMm));
    for (let i = 0; i <= steps; i++) {
      for (let j = 0; i + j <= steps; j++) {
        if ((on[0] * (steps - i - j) + on[1] * i + on[2] * j) * 2 < steps) continue;
        points.push(...a.map((v, axis) => v + ((b[axis] - v) * i + (c[axis] - v) * j) / steps));
      }
    }
  }
  return Float32Array.from(points);
}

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
  const dir = breedDirOf(id, entry);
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

    // 1. As many square millimetres are white in the file as were painted: the paint is neither lost nor spread.
    // Trap: compare AREAS, not shares of the whole skin. A folded dog's rebuilt solid has lost the skin the fold
    // hides (thigh on belly, chin on paws: a fifth of it lying curled), so the same saddle is a larger share of
    // the file with no paint gone anywhere. The check did compare shares until 2026-12-14 and failed every
    // lying breed at 1.26 to 1.4 while the white area itself was within 3 % (9 % on the Pomeranian's coarse coat).
    const source = measureArea(posed, mesh.indices, (_, vertex) => painted[vertex]);
    const written = measureArea(file.positions, file.indices, isWhite);
    const [paintedMm2, whiteMm2] = [source.marked * mmPerM * mmPerM, written.marked];
    // 2. Every white corner is where the painted SKIN is: within the rebuild's voxel and a facet of the saddle's edge.
    // Trap: the painted skin, not the painted vertices. A pose stretches skin (a greyhound's shoulder in Play bow:
    // triangles 10 mm long on an 80 mm dog), and a rebuilt corner in the middle of such a triangle, or on the
    // painted half of one at the saddle's edge, is white, rightly, and further from every painted vertex than
    // the reach. Counted against vertices until 2026-12-14, the greyhound's Play bow had 190 such corners: 113
    // of them on the saddle, and 77 a real leak, which is fixed in the transfer and not here.
    const reachMm = (output.report.rebuiltVoxelMm ?? 0) * 2 + 2;
    const grid = buildPointGrid(samplePaintedSkin(posed, mesh.indices, painted, mmPerM, reachMm / 4), reachMm);
    let astray = 0;
    file.indices.forEach((vertex, corner) => {
      if (isWhite(corner) && findNearest(grid, file.positions[vertex * 3], file.positions[vertex * 3 + 1], file.positions[vertex * 3 + 2], reachMm) < 0) astray++;
    });
    console.log(`${poseId} | ${output.report.rebuiltVoxelMm === null ? 'exact' : `rebuilt at ${output.report.rebuiltVoxelMm.toFixed(2)} mm`} | painted ${paintedMm2.toFixed(0)} mm², white ${whiteMm2.toFixed(0)} mm² in the file (× ${(whiteMm2 / paintedMm2).toFixed(2)}), which kept ${((written.all / (source.all * mmPerM * mmPerM)) * 100).toFixed(0)} % of the skin | ${astray} white corners astray`);
    expect(whiteMm2 / paintedMm2).toBeGreaterThan(0.75);
    expect(whiteMm2 / paintedMm2).toBeLessThan(WHITE_AREA_MOST);
    expect(astray).toBe(0);
  }, 120_000);
});
