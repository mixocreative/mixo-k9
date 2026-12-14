import { expect, test } from 'vitest';
import type { MeshData } from '../../contracts/meshData';
import { makeTestRig } from '../testRig';
import { countAllowedShells, SEPARATE_SHELLS } from './allowedShells';
import { joinMeshes, makeBox } from './testMeshes';

// The test rig's box (hip, knee) plus boxes apart from it, each held wholly by one joint added to the rig.
function withShells(bones: string[]): MeshData {
  const rig = makeTestRig();
  const boxes = bones.map((_, i) => makeBox([1 + i, 0, 0], [1.5 + i, 0.5, 0.5]));
  const joined = joinMeshes(rig, ...boxes);
  const joints = new Uint16Array((joined.positions.length / 3) * 4);
  const weights = new Float32Array(joints.length);
  joints.set(rig.joints);
  weights.set(rig.weights);
  boxes.forEach((_, i) => {
    for (let v = 8 * (i + 1); v < 8 * (i + 2); v++) [joints[v * 4], weights[v * 4]] = [2 + i, 1];
  });
  const names = [...rig.skeleton.names, ...bones];
  return { ...rig, ...joined, joints, weights, skeleton: { ...rig.skeleton, names } };
}

test('every allowlisted shell has its reason', () => {
  for (const shell of SEPARATE_SHELLS) expect(shell.why.length).toBeGreaterThan(20);
});

test('eyeballs and a tongue held by their own bones are allowed shells; the body is not', () => {
  expect(countAllowedShells(withShells([]))).toBe(0);
  expect(countAllowedShells(withShells(['eye.L', 'eye.R', 'tongue.02']))).toBe(3);
});

test('a piece held by any other bone is not allowed: an ear torn off still fails the one-piece rule', () => {
  expect(countAllowedShells(withShells(['ear.01.L', 'eye.L']))).toBe(1);
});
