// The round trip of blender/poses/make_poses.py: every pose as Blender posed and rendered it against what the
// app makes of the same catalogue item (resolveDogState on the live breed's detail mesh), vertex for vertex.
// It needs Blender's dump, so it runs only when K9_POSE_DUMP names the folder `make_poses.py --dump` wrote:
//   blender -b --factory-startup --python blender/poses/make_poses.py -- --dump C:/tmp/k9-poses
//   K9_POSE_DUMP=C:/tmp/k9-poses npm run test:slow -- pose-roundtrip
// Trap: dump and test must be of the same pose_table.py and the same live breed, or every row fails.
import { existsSync, readFileSync } from 'node:fs';
import { describe, expect, test } from 'vitest';
import { readBreedMesh } from '../../src/assets/readBreedMesh';
import { loadCatalogue, type IndexEntry } from '../../src/catalogue/loadCatalogue';
import type { PoseDocument } from '../../src/engine/pose/composePose';
import { resolveDogState } from '../../src/engine/resolveDogState';

const dump = process.env.K9_POSE_DUMP;
/** Blender skins in doubles and the app in float32; a real axis or order mistake is centimetres. */
const ROUND_TRIP_TOL_M = 0.0005;
const readJson = (file: string) => JSON.parse(readFileSync(file, 'utf8'));

describe.skipIf(!dump)('Blender pose = app pose', () => {
  const catalogue = loadCatalogue(readJson('catalogue/index.json').items as IndexEntry[], (path) => readJson(`catalogue/${path}`));
  const [[breed, entry]] = Object.entries(readJson('breeds/breeds.json') as Record<string, { live: string }>);
  const bytes = readFileSync(`breeds/${breed}/${entry.live.slice(0, 12)}/detail.glb`);
  const detail = readBreedMesh(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer);
  // A retired version shares its id with the one that replaced it; the dump is of the listed one.
  const poses = catalogue.items.filter((item) => item.kind === 'pose' && !item.retired && existsSync(`${dump}/${item.id}.f32`));

  test('the dump covers poses', () => expect(poses.length).toBeGreaterThan(0));

  test.each(poses.map((item) => [item.id, item.pose as PoseDocument] as const))('%s', async (id, pose) => {
    const mesh = await detail;
    const file = readFileSync(`${dump}/${id}.f32`);
    const blender = new Float32Array(file.buffer.slice(file.byteOffset, file.byteOffset + file.byteLength));
    const { positions } = resolveDogState(mesh, mesh.morphs.map(() => 0), pose);
    expect(blender.length).toBe(positions.length);
    const worst = positions.reduce((most, value, i) => Math.max(most, Math.abs(value - blender[i])), 0);
    console.log(`${id} | worst vertex error ${(worst * 1000).toFixed(3)} mm`);
    expect(worst).toBeLessThan(ROUND_TRIP_TOL_M);
  });
});
