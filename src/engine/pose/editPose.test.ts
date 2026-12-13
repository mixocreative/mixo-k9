import { expect, test } from 'vitest';
import type { Quat, SkeletonData } from '../../contracts/meshData';
import { multiplyQuat, quatAngleDeg, quatFromAxisDeg, rotateVec, type Vec3 } from '../math3d';
import { composePose, type PoseDocument } from './composePose';
import { dragTarget, findUnreached, hasEdits, isLocked, limitTurn, lockPaw, measurePose, mirrorPose, moveBody, readTwistDeg, resetEdits, resetJoint, rotateJoint, setTwistDeg, solveTwoBone } from './editPose';
import { LIMIT_SOFT_DEG, RIG_JOINTS } from './rigJoints';

const IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
const JOINTS: [string, string | null, Vec3][] = [
  ['pelvis', null, [0, 1, 0]],
  ...(['L', 'R'] as const).flatMap((side): [string, string, Vec3][] => {
    const x = side === 'L' ? 0.1 : -0.1;
    // The knee is in front of the hip-to-hock line, as a dog's is.
    return [[`thigh.${side}`, 'pelvis', [x, 1, 0]], [`shin.${side}`, `thigh.${side}`, [x, 0.55, 0.15]], [`hind_pastern.${side}`, `shin.${side}`, [x, 0.15, 0]], [`hind_paw.${side}`, `hind_pastern.${side}`, [x, 0, 0.05]]];
  }),
];

/** A pelvis with two hind legs, every bone unrolled: the smallest skeleton the limb tools work on. */
function makeLegs(): SkeletonData {
  const names = JOINTS.map(([name]) => name);
  const parents = JOINTS.map(([, parent]) => (parent ? names.indexOf(parent) : -1));
  return {
    names,
    parents,
    order: names.map((_, joint) => joint),
    restT: Float32Array.from(JOINTS.flatMap(([, , place], joint) => place.map((value, axis) => value - (parents[joint] < 0 ? 0 : JOINTS[parents[joint]][2][axis])))),
    restR: Float32Array.from(names.flatMap(() => [0, 0, 0, 1])),
    restS: Float32Array.from(names.flatMap(() => [1, 1, 1])),
    inverseBinds: Float32Array.from(JOINTS.flatMap(([, , place]) => [...IDENTITY.slice(0, 12), -place[0], -place[1], -place[2], 1])),
    parentMatrix: Float32Array.from(IDENTITY),
    parentRotation: [0, 0, 0, 1],
  };
}

const placeOf = (skeleton: SkeletonData, pose: PoseDocument | null, bone: string): Vec3 => {
  const frame = measurePose(skeleton, pose);
  const joint = frame.index.get(bone)!;
  return [frame.positions[joint * 3], frame.positions[joint * 3 + 1], frame.positions[joint * 3 + 2]];
};
const apart = (a: Vec3, b: Vec3) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
const expectAt = (actual: Vec3, expected: Vec3, digits = 4) => actual.forEach((value, axis) => expect(value).toBeCloseTo(expected[axis], digits));

test('two-bone IK puts the end on the target, keeps both lengths and bends toward the pole', () => {
  const solved = solveTwoBone([0, 1, 0], [0, 0.5, 0.1], [0, 0, 0], [0, 0.3, 0.2], [0, 0, 1]);
  expect(solved.reached).toBe(true);
  expectAt(solved.end, [0, 0.3, 0.2]);
  expect(apart([0, 1, 0], solved.mid)).toBeCloseTo(apart([0, 1, 0], [0, 0.5, 0.1]), 6);
  expect(apart(solved.mid, solved.end)).toBeCloseTo(apart([0, 0.5, 0.1], [0, 0, 0]), 6);
  // The knee is on the +Z side of the line from hip to paw, whatever side the target is.
  const line = [solved.end[1] - 1, solved.end[2]];
  expect(line[0] * solved.mid[2] - line[1] * (solved.mid[1] - 1)).toBeLessThan(0);
});

test('a target out of reach is clamped along its direction: no NaN, no stretched bone', () => {
  for (const target of [[0, -5, 0], [0, 1, 0], [3, 3, 3]] as Vec3[]) {
    const solved = solveTwoBone([0, 1, 0], [0, 0.5, 0.1], [0, 0, 0], target, [0, 0, 1]);
    expect(solved.reached).toBe(false);
    expect([...solved.mid, ...solved.end].every(Number.isFinite)).toBe(true);
    expect(apart([0, 1, 0], solved.mid)).toBeCloseTo(apart([0, 1, 0], [0, 0.5, 0.1]), 6);
    expect(apart(solved.mid, solved.end)).toBeCloseTo(apart([0, 0.5, 0.1], [0, 0, 0]), 6);
  }
});

test('a joint limit lets a turn through up to the limit, then gives less and less and stops', () => {
  const turn = (deg: number) => quatFromAxisDeg([1, 0, 0], deg);
  expect(limitTurn(turn(20), 30)).toEqual({ turn: turn(20), atStop: false });
  const angles = [31, 40, 90, 170].map((deg) => { const limited = limitTurn(turn(deg), 30); expect(limited.atStop).toBe(true); return quatAngleDeg(limited.turn); });
  for (const angle of angles) expect(angle).toBeGreaterThan(30);
  for (const angle of angles) expect(angle).toBeLessThanOrEqual(30 + LIMIT_SOFT_DEG);
  expect([...angles].sort((a, b) => a - b)).toEqual(angles); // a bigger pull never gives a smaller turn
  // The turn keeps its axis.
  expect(limitTurn(turn(90), 30).turn[0]).toBeGreaterThan(0);
});

test('a hand edit goes on top of the slider and the preset, and reset takes it off again', () => {
  const preset = quatFromAxisDeg([1, 0, 0], 20), edit = quatFromAxisDeg([0, 1, 0], 15);
  const pose: PoseDocument = { schemaVersion: '0.1.0', rigVersion: '0.1.0', layers: ['sit@2'], controls: { jawOpen: 1 }, overrides: { jaw: { fkDelta: preset } }, edits: { jaw: { fkDelta: edit, owner: 'fk' } } };
  const expected = multiplyQuat(edit, multiplyQuat(quatFromAxisDeg([1, 0, 0], 25), preset));
  composePose(pose).jaw.forEach((value, i) => expect(value).toBeCloseTo(expected[i], 6));
  expect(hasEdits(pose)).toBe(true);
  const back = resetEdits(pose);
  expect(hasEdits(back)).toBe(false);
  expect(back).toEqual({ schemaVersion: '0.1.0', rigVersion: '0.1.0', layers: ['sit@2'], controls: { jawOpen: 1 }, overrides: { jaw: { fkDelta: preset } } });
  // A malformed edit from an opened file is skipped, not NaN.
  expect(composePose({ ...pose, edits: { jaw: { fkDelta: [0, 0, 'x', 1] as unknown as Quat, owner: 'fk' } } }).jaw.every(Number.isFinite)).toBe(true);
});

test('rotating a joint turns it about the world axis asked for, whatever its parents have done', () => {
  const legs = makeLegs();
  // The whole dog turned a quarter about the vertical: its forward (+Z) now points along +X.
  const turned: PoseDocument = { schemaVersion: '0.1.0', rigVersion: '0.1.0', overrides: { pelvis: { fkDelta: quatFromAxisDeg([0, 1, 0], 90) } } };
  const [hip, knee] = [placeOf(legs, turned, 'thigh.L'), placeOf(legs, turned, 'shin.L')];
  const worldTurn = quatFromAxisDeg([0, 0, 1], 30);
  const { pose, atStop } = rotateJoint(legs, turned, 'thigh.L', worldTurn);
  expect(atStop).toBe(false);
  const swung = rotateVec(worldTurn, [knee[0] - hip[0], knee[1] - hip[1], knee[2] - hip[2]]);
  expectAt(placeOf(legs, pose, 'shin.L'), [hip[0] + swung[0], hip[1] + swung[1], hip[2] + swung[2]]);
  expect(pose.edits?.['thigh.L'].owner).toBe('fk');
  expect(pose.overrides).toEqual(turned.overrides); // the preset's own turn is never rewritten
});

test('a joint pushed past its limit stops there and says so', () => {
  const legs = makeLegs();
  const { pose, atStop } = rotateJoint(legs, null, 'thigh.L', quatFromAxisDeg([1, 0, 0], 170));
  expect(atStop).toBe(true);
  expect(quatAngleDeg(composePose(pose)['thigh.L'])).toBeLessThanOrEqual(RIG_JOINTS['thigh.L'].limitDeg + LIMIT_SOFT_DEG + 1e-6);
  // A preset already past the limit is not pulled back by a small hand turn.
  const far: PoseDocument = { schemaVersion: '0.1.0', rigVersion: '0.1.0', overrides: { 'thigh.L': { fkDelta: quatFromAxisDeg([1, 0, 0], 150) } } };
  expect(quatAngleDeg(composePose(rotateJoint(legs, far, 'thigh.L', quatFromAxisDeg([1, 0, 0], -5)).pose)['thigh.L'])).toBeCloseTo(145, 3);
});

test('a dragged paw lands on its target with the knee still forward and the foot still flat', () => {
  const legs = makeLegs();
  const target: Vec3 = [0.1, 0.3, 0.25];
  const { pose, reached } = dragTarget(legs, null, 'hind.L', target);
  expect(reached).toBe(true);
  expectAt(placeOf(legs, pose, 'hind_paw.L'), target);
  const [hip, knee, hock, paw] = ['thigh.L', 'shin.L', 'hind_pastern.L', 'hind_paw.L'].map((bone) => placeOf(legs, pose, bone));
  expect(apart(hip, knee)).toBeCloseTo(apart([0.1, 1, 0], [0.1, 0.55, 0.15]), 5);
  expect(apart(knee, hock)).toBeCloseTo(apart([0.1, 0.55, 0.15], [0.1, 0.15, 0]), 5);
  expectAt([paw[0] - hock[0], paw[1] - hock[1], paw[2] - hock[2]], [0, -0.15, 0.05]); // the foot faces as it did
  // The knee is in front of the line from hip to hock.
  const line = [hock[1] - hip[1], hock[2] - hip[2]];
  expect(line[0] * (knee[2] - hip[2]) - line[1] * (knee[1] - hip[1])).toBeLessThan(0);
  expect(Object.values(pose.edits ?? {}).map((edit) => edit.owner)).toEqual(['ik', 'ik', 'ik']);
  // The other leg was not touched.
  expectAt(placeOf(legs, pose, 'hind_paw.R'), [-0.1, 0, 0.05]);
});

test('a paw dragged out of reach is shown as not reached and the limb stays whole', () => {
  const legs = makeLegs();
  const { pose, reached } = dragTarget(legs, null, 'hind.L', [0.1, -2, 3]);
  expect(reached).toBe(false);
  expect(Array.from(measurePose(legs, pose).positions).every(Number.isFinite)).toBe(true);
  expect(apart(placeOf(legs, pose, 'thigh.L'), placeOf(legs, pose, 'shin.L'))).toBeCloseTo(apart([0.1, 1, 0], [0.1, 0.55, 0.15]), 5);
});

test('a locked paw stays planted when the body moves or turns, and is let go by a turn of its own leg', () => {
  const legs = makeLegs();
  const locked = lockPaw(legs, null, 'hind.L', true);
  expect(isLocked(locked, 'hind.L')).toBe(true);
  const lowered = moveBody(legs, locked, [0, -0.2, 0.05]);
  expectAt(placeOf(legs, lowered, 'pelvis'), [0, 0.8, 0.05]);
  expectAt(placeOf(legs, lowered, 'hind_paw.L'), [0.1, 0, 0.05]);
  expectAt(placeOf(legs, lowered, 'hind_paw.R'), [-0.1, -0.2, 0.1]); // the free paw went with the body
  expect(findUnreached(legs, lowered)).toEqual([]);

  const rolled = rotateJoint(legs, lowered, 'pelvis', quatFromAxisDeg([0, 0, 1], 12)).pose;
  expectAt(placeOf(legs, rolled, 'hind_paw.L'), [0.1, 0, 0.05], 3);

  // Pulled far too high, the paw cannot stay: it is listed with the place it should be.
  const [missed] = findUnreached(legs, moveBody(legs, locked, [0, 2, 0]));
  expect(missed.chainId).toBe('hind.L');
  expectAt(missed.target, [0.1, 0, 0.05]);

  // An explicit turn of the shin wins over the lock (a solver never overwrites an explicit edit).
  expect(isLocked(rotateJoint(legs, lowered, 'shin.L', quatFromAxisDeg([1, 0, 0], 10)).pose, 'hind.L')).toBe(false);
  // Reset of the body bone takes its move away as well.
  expect(resetJoint(legs, moveBody(legs, null, [0, 0.3, 0]), 'pelvis').bodyMoveNorm).toBeUndefined();
});

test('mirror copies one side to the other, preset and hand together, and leaves the middle alone', () => {
  const legs = makeLegs();
  const preset: PoseDocument = { schemaVersion: '0.1.0', rigVersion: '0.1.0', overrides: { 'thigh.L': { fkDelta: quatFromAxisDeg([1, 0, 0], -20) }, pelvis: { fkDelta: quatFromAxisDeg([1, 0, 0], 5) } } };
  const raised = lockPaw(legs, rotateJoint(legs, preset, 'shin.L', quatFromAxisDeg([0.3, 0.2, 0.9], 25)).pose, 'hind.L', true);
  const both = mirrorPose(raised, 'L');
  for (const bone of ['shin', 'hind_pastern', 'hind_paw']) {
    const [left, right] = [placeOf(legs, both, `${bone}.L`), placeOf(legs, both, `${bone}.R`)];
    expectAt(right, [-left[0], left[1], left[2]]);
  }
  expect(both.overrides).toEqual(preset.overrides);
  expect(both.contacts?.['hind.R'].targetNorm).toEqual(both.contacts!['hind.L'].targetNorm.map((value, axis) => (axis === 0 ? -value : value)));
  // From the untouched side, mirror puts the raised leg back down and lets its lock go.
  const down = mirrorPose(raised, 'R');
  expectAt(placeOf(legs, down, 'hind_paw.L'), (() => { const right = placeOf(legs, raised, 'hind_paw.R'); return [-right[0], right[1], right[2]] as Vec3; })());
  expect(isLocked(down, 'hind.L')).toBe(false);
});

test('the twist slider turns a bone about its own length and reads back what it set', () => {
  const legs = makeLegs();
  const swung = rotateJoint(legs, null, 'thigh.L', quatFromAxisDeg([1, 0, 0], 25)).pose;
  const knee = placeOf(legs, swung, 'shin.L');
  const twisted = setTwistDeg(legs, swung, 'thigh.L', 30).pose;
  expect(readTwistDeg(legs, twisted, 'thigh.L')).toBeCloseTo(30, 4);
  expectAt(placeOf(legs, twisted, 'shin.L'), knee); // the bone still points where it did
  expect(apart(placeOf(legs, twisted, 'hind_pastern.L'), placeOf(legs, swung, 'hind_pastern.L'))).toBeGreaterThan(0.01);
});
