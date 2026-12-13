// A dog posed by hand through the whole export (spec §04 "Posing by hand", DECISIONS D-POSE-1): three hand
// poses of every released breed, each must come out Printable on the phone's voxel budget. Slow, so it is in
// `npm run test:slow` only. The poses are made with the commands the pointer calls (editPose.ts), on the
// stand preset: a paw given, the head turned and lifted, and a crouch on four locked paws.
import { readFileSync } from 'node:fs';
import { describe, expect, test } from 'vitest';
import { readBreedMesh } from '../../src/assets/readBreedMesh';
import { listForBreed, loadCatalogue, type IndexEntry } from '../../src/catalogue/loadCatalogue';
import type { SkeletonData } from '../../src/contracts/meshData';
import { runExportPipeline } from '../../src/engine/export/runExportPipeline';
import { DEFAULT_TARGET_HEIGHT_MM, SDF_MAX_VOXELS_PHONE } from '../../src/engine/limits';
import { quatFromAxisDeg, type Vec3 } from '../../src/engine/math3d';
import type { PoseDocument } from '../../src/engine/pose/composePose';
import { dragTarget, lockPaw, measurePose, moveBody, rotateJoint } from '../../src/engine/pose/editPose';
import { RIG_CHAINS } from '../../src/engine/pose/rigJoints';

const readJson = (file: string) => JSON.parse(readFileSync(file, 'utf8'));
const catalogue = loadCatalogue(readJson('catalogue/index.json').items as IndexEntry[], (path) => readJson(`catalogue/${path}`));
const breeds = Object.entries(readJson('breeds/breeds.json') as Record<string, { live: string }>);

const tipOf = (skeleton: SkeletonData, pose: PoseDocument, chainId: string): Vec3 => {
  const frame = measurePose(skeleton, pose);
  const joint = frame.index.get(RIG_CHAINS[chainId].tip)!;
  return [frame.positions[joint * 3], frame.positions[joint * 3 + 1], frame.positions[joint * 3 + 2]];
};

const HAND_POSES: Record<string, (skeleton: SkeletonData, stand: PoseDocument) => PoseDocument> = {
  'a paw given': (skeleton, stand) => {
    const [x, y, z] = tipOf(skeleton, stand, 'front.R');
    const unit = measurePose(skeleton, stand).unit;
    return dragTarget(skeleton, stand, 'front.R', [x, y + unit * 0.35, z + unit * 0.3]).pose;
  },
  'head turned and lifted': (skeleton, stand) => {
    const turned = rotateJoint(skeleton, stand, 'head', quatFromAxisDeg([0, 1, 0], 40)).pose;
    return rotateJoint(skeleton, turned, 'neck.01', quatFromAxisDeg([1, 0, 0], -20)).pose;
  },
  'a crouch on four locked paws': (skeleton, stand) => {
    let pose = stand;
    for (const chainId of ['front.L', 'front.R', 'hind.L', 'hind.R']) pose = lockPaw(skeleton, pose, chainId, true);
    return moveBody(skeleton, pose, [0, -measurePose(skeleton, pose).unit * 0.2, 0]);
  },
};

describe.each(breeds)('%s', (id, entry) => {
  const dir = `breeds/${id}/${entry.live.slice(0, 12)}`;
  const manifest = readJson(`${dir}/manifest.json`);
  const stand = listForBreed(catalogue, manifest).find((item) => item.kind === 'pose' && item.id === 'stand')!.pose as PoseDocument;
  const bytes = readFileSync(`${dir}/detail.glb`);
  const detail = readBreedMesh(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer);

  test.each(Object.keys(HAND_POSES))('%s: Printable', async (name) => {
    const mesh = await detail;
    const pose = HAND_POSES[name](mesh.skeleton, stand);
    expect(Object.keys(pose.edits ?? {}).length, 'the pose is a hand edit').toBeGreaterThan(0);
    const started = performance.now();
    const { report } = await runExportPipeline(mesh, {
      appVersion: '0.0.0',
      breed: { id, assetRevision: entry.live, topologyRevision: manifest.topologyRevision },
      fit: {},
      morphWeights: Object.fromEntries((manifest.shapeKeys ?? []).map((key: string) => [key, 0])),
      pose,
      colour: { baseHex: null, lightness: 0, lighterBelly: true, pattern: null, paint: null },
      export: { printProfile: 'resin', format: 'stl', size: { kind: 'target', dimension: 'height', mm: DEFAULT_TARGET_HEIGHT_MM } },
    }, undefined, SDF_MAX_VOXELS_PHONE);
    console.log(`${id} | ${name} | ${report.label} ${report.failing.join(' ')} ${report.warnings.join(' ')} | ${((performance.now() - started) / 1000).toFixed(1)} s | ${report.rebuiltVoxelMm === null ? 'exact' : `${report.rebuiltVoxelMm.toFixed(2)} mm`}`);
    expect(report.failing).toEqual([]);
    expect(report.label).toBe('printable');
  }, 120_000);
});
