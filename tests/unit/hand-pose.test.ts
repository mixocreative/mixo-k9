// Posing by hand on every released breed's own skeleton (DECISIONS D-POSE-1): the limb tables of rigJoints.ts
// name real bones, a dragged paw lands, a locked paw holds, and the "tips over" check speaks only when a hand
// edit tipped a dog that stood. The pure rules are in src/engine/pose/editPose.test.ts, on a toy skeleton.
import { readFileSync } from 'node:fs';
import { describe, expect, test } from 'vitest';
import { readBreedMesh } from '../../src/assets/readBreedMesh';
import { listForBreed, loadCatalogue, type IndexEntry } from '../../src/catalogue/loadCatalogue';
import type { Vec3 } from '../../src/engine/math3d';
import { checkPoseStands } from '../../src/engine/pose/checkPoseStands';
import type { PoseDocument } from '../../src/engine/pose/composePose';
import { dragTarget, findUnreached, lockPaw, measurePose, mirrorPose, moveBody } from '../../src/engine/pose/editPose';
import { BODY_BONE, RIG_CHAINS, RIG_JOINTS } from '../../src/engine/pose/rigJoints';

const readJson = (file: string) => JSON.parse(readFileSync(file, 'utf8'));
const catalogue = loadCatalogue(readJson('catalogue/index.json').items as IndexEntry[], (path) => readJson(`catalogue/${path}`));
const breeds = Object.entries(readJson('breeds/breeds.json') as Record<string, { live: string }>);

describe.each(breeds)('%s', (id, entry) => {
  const dir = `breeds/${id}/${entry.live.slice(0, 12)}`;
  const manifest = readJson(`${dir}/manifest.json`);
  const bytes = readFileSync(`${dir}/preview.glb`);
  const preview = readBreedMesh(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer);
  const poseOf = (poseId: string) => listForBreed(catalogue, manifest).find((item) => item.kind === 'pose' && item.id === poseId)?.pose as PoseDocument;
  const tipOf = async (pose: PoseDocument | null, chainId: string): Promise<Vec3> => {
    const frame = measurePose((await preview).skeleton, pose);
    const joint = frame.index.get(RIG_CHAINS[chainId].tip)!;
    return [frame.positions[joint * 3], frame.positions[joint * 3 + 1], frame.positions[joint * 3 + 2]];
  };

  test('every joint and limb of the rig tables is a bone of this breed', async () => {
    const { names } = (await preview).skeleton;
    for (const bone of [...Object.keys(RIG_JOINTS), BODY_BONE, ...Object.values(RIG_CHAINS).flatMap((chain) => [...chain.bones, chain.tip])]) expect(names, bone).toContain(bone);
    for (const joint of Object.values(RIG_JOINTS)) if (joint.tip) expect(names).toContain(joint.tip);
  });

  test('a front paw dragged up and forward lands there; its mirror lands on the other side', async () => {
    const { skeleton } = await preview;
    const stand = poseOf('stand');
    const from = await tipOf(stand, 'front.R');
    const unit = measurePose(skeleton, stand).unit;
    const target: Vec3 = [from[0], from[1] + unit * 0.35, from[2] + unit * 0.3];
    const { pose, reached } = dragTarget(skeleton, stand, 'front.R', target);
    expect(reached).toBe(true);
    (await tipOf(pose, 'front.R')).forEach((value, axis) => expect(value).toBeCloseTo(target[axis], 3));
    // The other three paws did not move.
    for (const chainId of ['front.L', 'hind.L', 'hind.R']) expect(await tipOf(pose, chainId)).toEqual(await tipOf(stand, chainId));
    const left = await tipOf(mirrorPose(pose, 'R'), 'front.L');
    [-target[0], target[1], target[2]].forEach((value, axis) => expect(left[axis]).toBeCloseTo(value, 2));
  });

  test('locked paws stay planted while the body is pushed down, and say so when it is pulled out of reach', async () => {
    const { skeleton } = await preview;
    let pose: PoseDocument = poseOf('stand');
    const paws = ['front.L', 'front.R', 'hind.L', 'hind.R'];
    const planted = await Promise.all(paws.map((chainId) => tipOf(pose, chainId)));
    for (const chainId of paws) pose = lockPaw(skeleton, pose, chainId, true);
    const unit = measurePose(skeleton, pose).unit;
    const crouched = moveBody(skeleton, pose, [0, -unit * 0.2, 0]);
    expect(findUnreached(skeleton, crouched)).toEqual([]);
    for (const [i, chainId] of paws.entries()) (await tipOf(crouched, chainId)).forEach((value, axis) => expect(value).toBeCloseTo(planted[i][axis], 3));
    expect(findUnreached(skeleton, moveBody(skeleton, pose, [0, unit, 0])).map((miss) => miss.chainId).sort()).toEqual([...paws].sort());
  });

  test('the tips-over check speaks only when a hand edit tipped a standing dog', async () => {
    const mesh = await preview;
    const weights = mesh.morphs.map(() => 0);
    const stand = poseOf('stand');
    const unit = measurePose(mesh.skeleton, stand).unit;
    expect(checkPoseStands(mesh, weights, stand)).toBeNull(); // not edited: the catalogue's own note speaks
    // The head lifted a little: all four paws are where they were, and it stands.
    const snout = await tipOf(stand, 'head');
    expect(checkPoseStands(mesh, weights, dragTarget(mesh.skeleton, stand, 'head', [snout[0], snout[1] + unit * 0.1, snout[2]]).pose)).toBe(true);
    // Both hind paws pulled up under the belly: nothing holds the back end.
    let lifted: PoseDocument = stand;
    for (const chainId of ['hind.L', 'hind.R']) {
      const at = await tipOf(lifted, chainId);
      lifted = dragTarget(mesh.skeleton, lifted, chainId, [at[0], at[1] + unit * 0.4, at[2] + unit * 0.2]).pose;
    }
    expect(checkPoseStands(mesh, weights, lifted)).toBe(false);
    // A sitting preset does not pass the literal check to begin with, so an edit of it says nothing rather than cry wolf.
    const sit = poseOf('sit');
    const sitPaw = await tipOf(sit, 'front.R');
    expect(checkPoseStands(mesh, weights, dragTarget(mesh.skeleton, sit, 'front.R', [sitPaw[0], sitPaw[1] + unit * 0.3, sitPaw[2] + unit * 0.2]).pose)).not.toBe(false);
  });
});
