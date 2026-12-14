import { expect, test } from 'vitest';
import type { MeshData } from '../../contracts/meshData';
import { evaluateGeometry } from '../evaluateGeometry';
import { multiplyMatrices, quatFromAxisDeg, writeTrsMatrix } from '../math3d';
import { measureRestJoints } from '../pose/poseSkeleton';
import { solveSkeleton } from '../pose/solveSkeleton';
import { resolveDogState } from '../resolveDogState';
import { makeTestRig } from '../testRig';
import { fitJoints, placeViewportBones } from './fitJoints';

// A leg of three vertices on the test rig's two joints: one on the hip, one AT the knee that both bones hold
// half of, one at the top that the knee holds. `wide` moves the knee and all above it 0.2 m sideways (the joint
// moves); `tall` raises only the top (the bone stretches, the joint stays).
function makeLeg(): MeshData {
  const moved = (x: number, y: number, vertices: number[]) => Float32Array.from({ length: 9 }, (_, i) => (vertices.includes(Math.floor(i / 3)) ? [x, y, 0][i % 3] : 0));
  return {
    ...makeTestRig(),
    positions: Float32Array.from([0, 0, 0, 0, 0.5, 0, 0, 1, 0]),
    indices: Uint32Array.from([0, 1, 2]),
    joints: Uint16Array.from([0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0]),
    weights: Float32Array.from([1, 0, 0, 0, 0.5, 0.5, 0, 0, 1, 0, 0, 0]),
    morphs: [{ name: 'fit.wide.max', deltas: moved(0.2, 0, [1, 2]) }, { name: 'fit.tall.max', deltas: moved(0, 0.5, [2]) }],
  };
}
const KNEE_BENT = { knee: quatFromAxisDeg([0, 0, 1], 90) };
const close = (values: number[]) => values.map((value) => expect.closeTo(value, 5));

test('with no morph on, the fitted skeleton is the mesh\'s own', () => {
  const leg = makeLeg();
  expect(fitJoints(leg, [0, 0])).toBe(leg.skeleton);
  expect(fitJoints(leg, [])).toBe(leg.skeleton);
});

test('a joint moves with the skin at the joint, not with all the skin its bone holds', () => {
  const leg = makeLeg();
  // The hip is a root: it has no parent to share skin with and goes with the mean of all it holds (0.5 × 0.2 of 1.5).
  expect(Array.from(measureRestJoints(fitJoints(leg, [1, 0])))).toEqual(close([0.2 / 3, 0, 0, 0.2, 0.5, 0]));
  expect(Array.from(measureRestJoints(fitJoints(leg, [0.5, 0])))).toEqual(close([0.1 / 3, 0, 0, 0.1, 0.5, 0]));
  // The knee's bone holds the raised top, but the skin at the knee did not move: neither does the knee.
  expect(Array.from(measureRestJoints(fitJoints(leg, [0, 1])))).toEqual(close([0, 0, 0, 0, 0.5, 0]));
});

test('at rest the fitted skeleton leaves every vertex where the morphs put it', () => {
  const leg = makeLeg();
  const { skinMatrices } = solveSkeleton(fitJoints(leg, [1, 1]), {});
  expect(Array.from(evaluateGeometry(leg, { morphWeights: [1, 1], skinMatrices, liftM: 0 }))).toEqual(close([0, 0, 0, 0.2, 0.5, 0, 0.2, 1.5, 0]));
});

test('a fitted dog bends about the joint the fit moved: the skin at the knee stays at the knee', () => {
  const leg = makeLeg();
  const bent = (skeleton: MeshData['skeleton']) => Array.from(evaluateGeometry(leg, { morphWeights: [1, 0], skinMatrices: solveSkeleton(skeleton, KNEE_BENT).skinMatrices, liftM: 0 }));
  // The knee is at (0.2, 0.5): the vertex there does not move, the top swings a quarter turn about it.
  expect(bent(fitJoints(leg, [1, 0]))).toEqual(close([0, 0, 0, 0.2, 0.5, 0, -0.3, 0.5, 0]));
  // The fault this guards: bent about the unfitted knee at (0, 0.5), the vertex at the knee is dragged off it.
  expect(bent(leg.skeleton).slice(3, 6)).toEqual(close([0.1, 0.6, 0]));
  // resolveDogState is the one door: it must take the fitted road.
  const state = resolveDogState(leg, [1, 0], { schemaVersion: '0.1.0', rigVersion: '0.1.0', id: 'bent', layers: [], controls: {}, overrides: { knee: { fkDelta: KNEE_BENT.knee } } });
  expect(Array.from(state.positions.subarray(3, 6))).toEqual(close([0.2, 0.5 + state.liftM, 0]));
  expect(state.skeleton).not.toBe(leg.skeleton);
});

test('placeViewportBones: bones put there and skinned from the GLB\'s own inverse binds draw the fitted pose', () => {
  const leg = makeLeg();
  const { skeleton } = leg;
  const solved = solveSkeleton(fitJoints(leg, [1, 1]), { hip: quatFromAxisDeg([1, 0, 0], 30), ...KNEE_BENT });
  const places = placeViewportBones(skeleton, solved);
  // What Babylon does: each bone's matrix from its parent's, then times the inverse bind it loaded.
  const [world, local, skin] = [new Float32Array(32), new Float32Array(16), new Float32Array(32)];
  for (const joint of skeleton.order) {
    const turn = Array.from(solved.localRotations.subarray(joint * 4, joint * 4 + 4)) as [number, number, number, number];
    writeTrsMatrix(local, 0, places, joint * 3, turn, skeleton.restS, joint * 3);
    if (skeleton.parents[joint] < 0) multiplyMatrices(world, joint * 16, skeleton.parentMatrix, 0, local, 0);
    else multiplyMatrices(world, joint * 16, world, skeleton.parents[joint] * 16, local, 0);
    multiplyMatrices(skin, joint * 16, world, joint * 16, skeleton.inverseBinds, joint * 16);
  }
  expect(Array.from(skin)).toEqual(close(Array.from(solved.skinMatrices)));
  // Not where the joints are: the knee bone is drawn away from the fitted knee, which the handles read from worldMatrices.
  expect(Array.from(solved.worldMatrices.subarray(28, 31))).not.toEqual(close(Array.from(places.subarray(3, 6))));
});
