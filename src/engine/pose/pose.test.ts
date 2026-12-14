import { expect, test } from 'vitest';
import type { Quat } from '../../contracts/meshData';
import { evaluateGeometry } from '../evaluateGeometry';
import { quatFromAxisDeg, rotateVec, writeTrsMatrix } from '../math3d';
import { resolveDogState } from '../resolveDogState';
import { makeTestRig } from '../testRig';
import { composePose } from './composePose';
import { findTailLift } from './layTailOnFloor';
import { RIG_CONTROLS } from './rigControls';
import { solveSkeleton } from './solveSkeleton';

const X = [1, 0, 0] as const;
const pose = (overrides: Record<string, { fkDelta: Quat }>, controls: Record<string, number> = {}) => ({ schemaVersion: '0.1.0', rigVersion: '0.1.0', overrides, controls });
/** Equal to five decimals: float32 positions and their float64 expectations differ past the seventh. */
const near = (actual: ArrayLike<number>, expected: ArrayLike<number>) => {
  const round = (values: ArrayLike<number>) => Array.from(values, (value) => Math.round(value * 1e5) / 1e5 + 0);
  expect(round(actual)).toEqual(round(expected));
};

test('the rest pose leaves every vertex where it was authored', () => {
  const rig = makeTestRig();
  const state = resolveDogState(rig, [0, 0], null);
  near(state.positions, rig.positions);
  expect(state.liftM).toBe(0);
});

test('a bone turn moves the vertices that bone carries, about the joint, in model axes', () => {
  const rig = makeTestRig();
  const { skinMatrices } = solveSkeleton(rig.skeleton, composePose(pose({ knee: { fkDelta: quatFromAxisDeg(X, 90) } })));
  const posed = evaluateGeometry(rig, { morphWeights: [0, 0], skinMatrices, liftM: 0 });
  const top = [0, 1, 2, 3, 4, 5, 6, 7].filter((vertex) => rig.positions[vertex * 3 + 1] > 0.5);
  expect(top).toHaveLength(4);
  // A top corner (x, 1, z) is 0.5 m above the knee. Turned 90° about +X it ends 0.5 m in front of the knee, at its height minus z.
  for (const vertex of top) {
    const [x, , z] = rig.positions.subarray(vertex * 3, vertex * 3 + 3);
    near(posed.subarray(vertex * 3, vertex * 3 + 3), [x, 0.5 - z, 0.5]);
  }
  // The other four did not move: the hip was not turned.
  for (const vertex of [0, 1, 2, 3, 4, 5, 6, 7].filter((v) => !top.includes(v))) near(posed.subarray(vertex * 3, vertex * 3 + 3), rig.positions.subarray(vertex * 3, vertex * 3 + 3));
});

test('the same turn gives the same pose whatever roll the bone was authored with', () => {
  const plain = makeTestRig();
  const rolled = makeTestRig();
  // Roll the knee 90° about its own length (Y): its local X now points along the model's Z.
  const roll = quatFromAxisDeg([0, 1, 0], 90);
  rolled.skeleton.restR.set(roll, 4);
  writeTrsMatrix(rolled.skeleton.inverseBinds, 16, [0, -0.5, 0], 0, [-roll[0], -roll[1], -roll[2], roll[3]], [1, 1, 1], 0);
  const turn = pose({ knee: { fkDelta: quatFromAxisDeg(X, 40) } });
  near(resolveDogState(rolled, [0, 0], turn).positions, resolveDogState(plain, [0, 0], turn).positions);
});

test('the posed dog is put back on the floor by its lowest vertex', () => {
  const rig = makeTestRig();
  // Tipped 90° forward about the hip, the box lies along +Z and its underside is 0.1 m below the joint.
  const state = resolveDogState(rig, [0, 0], pose({ hip: { fkDelta: quatFromAxisDeg(X, 90) } }));
  expect(state.liftM).toBeCloseTo(0.1, 5);
  expect(Math.min(...Array.from(state.positions).filter((_, i) => i % 3 === 1))).toBeCloseTo(0, 5);
});

test('a tail hanging below the rest of the dog is swung up to the floor; one above it is left alone', () => {
  // The rig's upper half is the tail here: hung from its root (y 0.5) down to y -0.2, under the floor at 0.
  const rig = makeTestRig();
  const dog = { ...rig, skeleton: { ...rig.skeleton, names: ['pelvis', 'tail.01'] } };
  const { worldMatrices } = solveSkeleton(dog.skeleton, {});
  const isTail = (vertex: number) => rig.positions[vertex * 3 + 1] > 0.5;
  const hung = Float32Array.from(rig.positions, (value, i) => (i % 3 === 1 && isTail((i - 1) / 3) ? 0.5 - (value - 0.5) * 1.4 : value));
  expect(findTailLift(dog, dog.skeleton, worldMatrices, rig.positions)).toBeNull();

  const lift = findTailLift(dog, dog.skeleton, worldMatrices, hung)!;
  const lifted = Array.from({ length: 8 }, (_, vertex) => vertex).filter(isTail).map((vertex) => 0.5 + rotateVec(lift['tail.01'], [hung[vertex * 3], hung[vertex * 3 + 1] - 0.5, hung[vertex * 3 + 2]])[1]);
  expect(Math.min(...lifted)).toBeCloseTo(0, 2); // on the floor: not under it, and not waved in the air
});

test('a slider turns its bones on top of the preset, clamped to its range', () => {
  const [turn] = RIG_CONTROLS.jawOpen.turns;
  const preset = quatFromAxisDeg(X, 10);
  const open = composePose(pose({ [turn.bone]: { fkDelta: preset } }, { jawOpen: 5 }))[turn.bone];
  // 5 is past the slider's end of 1: the jaw opens its full turn and no further, on top of the preset's 10°.
  near(open, quatFromAxisDeg(X, 10 + turn.deg));
  // Below the slider's start of 0 the jaw stays where the preset left it.
  near(composePose(pose({ [turn.bone]: { fkDelta: preset } }, { jawOpen: -1 }))[turn.bone], preset);
});

test('a control the rig lacks, a NaN value and a malformed bone turn are skipped, never NaN', () => {
  const deltas = composePose({
    schemaVersion: '0.1.0', rigVersion: '0.1.0',
    controls: { wingFlap: 1, headTurn: Number.NaN },
    overrides: { hip: { fkDelta: [0, 0, 0] as unknown as Quat }, knee: {} as { fkDelta: Quat } },
  });
  expect(deltas).toEqual({});
  expect(composePose(null)).toEqual({});
});

test('a pose naming a bone the breed lacks still solves', () => {
  const rig = makeTestRig();
  const state = resolveDogState(rig, [0, 0], pose({ wing: { fkDelta: quatFromAxisDeg(X, 90) } }));
  near(state.positions, rig.positions);
});
