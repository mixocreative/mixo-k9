// Changes a pose document by hand (spec §04 "Manual posing", DECISIONS D-POSE-1): turn one joint (Rotate
// joints), pull a paw or the head to a place and move the body (Drag paws), lock a paw, mirror, reset. Pure:
// a pose and a skeleton in, a new pose out; the tools in src/render/syncPose.ts and the panels only call these.
//
// Every hand edit is stored as a turn per bone ON TOP of the preset and sliders (`pose.edits`), so the engine
// that draws and exports the dog needs no solver: a dragged limb is solved here, once, when it is dragged.
// Trap: a turn is written in the frame composePose reads it in: model axes, carried round by the PARENT's
// whole turn from rest. A turn seen on screen is in the world's axes; `rotateJoint` converts. Mix them up and
// a joint turns the right way only while its parents are at rest.
import type { Quat, SkeletonData } from '../../contracts/meshData';
import { conjugateQuat, IDENTITY_QUAT, multiplyQuat, normalizeQuat, quatAngleDeg, quatBetween, quatFromAxisDeg, rotateVec, type Vec3 } from '../math3d';
import { composePose, POSE_VERSIONS, readVec3, type PoseDeltas, type PoseDocument } from './composePose';
import { measurePoseUnit, measureRestJoints, poseSkeleton } from './poseSkeleton';
import { BODY_BONE, CONTACT_FRAME, LIMIT_SOFT_DEG, mirrorId, RIG_CHAINS, RIG_JOINTS, sideOf, type Side } from './rigJoints';

/** A joint the rig table does not list still stops somewhere. */
const DEFAULT_LIMIT_DEG = 60;
/** A limb is never solved quite straight: at full stretch the knee has no side to bend to and flips. */
const REACH_KEEP = 0.001;
/** A paw this far from where it was asked to be, as a share of its limb's length, is shown as not reaching. */
const REACH_TOL = 0.02;
/** A hand edit smaller than this (about 0.03°) is no edit: the bone is back on its preset. */
const NO_TURN = 1 - 1e-7;

const sub = (a: ArrayLike<number>, b: ArrayLike<number>): Vec3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const add = (a: ArrayLike<number>, b: ArrayLike<number>, scale = 1): Vec3 => [a[0] + b[0] * scale, a[1] + b[1] * scale, a[2] + b[2] * scale];
const dot = (a: ArrayLike<number>, b: ArrayLike<number>) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const lengthOf = (a: ArrayLike<number>) => Math.hypot(a[0], a[1], a[2]);
const unitOf = (a: Vec3, fallback: Vec3): Vec3 => { const length = lengthOf(a); return length > 1e-9 ? [a[0] / length, a[1] / length, a[2] / length] : fallback; };
const at = (array: Float32Array, joint: number): Vec3 => [array[joint * 3], array[joint * 3 + 1], array[joint * 3 + 2]];

/** A posed skeleton as the tools need it: where each joint is and how far it has turned from rest. */
export interface PoseFrame {
  index: Map<string, number>;
  /** x, y, z per joint, model metres, BEFORE the floor lift (resolveDogState adds that to what is drawn). */
  positions: Float32Array;
  /** The same at rest. */
  rest: Float32Array;
  /** Each joint's whole turn from rest, in model axes: its parent's, then its own. */
  turns: Quat[];
  /** Metres per unit of a saved place (poseSkeleton.ts measurePoseUnit). */
  unit: number;
}

export function measurePose(skeleton: SkeletonData, pose: PoseDocument | null): PoseFrame {
  const deltas = composePose(pose);
  const { worldMatrices } = poseSkeleton(skeleton, pose);
  const count = skeleton.names.length;
  const positions = Float32Array.from({ length: count * 3 }, (_, i) => worldMatrices[Math.floor(i / 3) * 16 + 12 + (i % 3)]);
  const turns: Quat[] = new Array(count);
  for (const joint of skeleton.order) {
    const own = deltas[skeleton.names[joint]] ?? IDENTITY_QUAT;
    turns[joint] = skeleton.parents[joint] < 0 ? own : multiplyQuat(turns[skeleton.parents[joint]], own);
  }
  return { index: new Map(skeleton.names.map((name, joint) => [name, joint])), positions, rest: measureRestJoints(skeleton), turns, unit: measurePoseUnit(skeleton) };
}

/** The pose without its hand edits: what each bone's edit sits on top of. */
const composeBase = (pose: PoseDocument | null): PoseDeltas => composePose(pose ? { ...pose, edits: undefined } : null);

/**
 * Holds a turn inside a joint's limit. Up to the limit it is untouched; past it, it gives less and less and
 * stops LIMIT_SOFT_DEG beyond (a hard wall makes a dragged joint judder against it). `atStop` is true as soon
 * as the limit is passed: the handle then shows the stop.
 */
export function limitTurn(turn: Quat, limitDeg: number): { turn: Quat; atStop: boolean } {
  const angle = quatAngleDeg(turn);
  if (angle <= limitDeg) return { turn, atStop: false };
  const kept = Math.min(180, limitDeg + LIMIT_SOFT_DEG * (1 - Math.exp(-(angle - limitDeg) / LIMIT_SOFT_DEG)));
  const sign = turn[3] < 0 ? -1 : 1;
  const axis = unitOf([turn[0] * sign, turn[1] * sign, turn[2] * sign], [1, 0, 0]);
  return { turn: quatFromAxisDeg(axis, kept), atStop: true };
}

/**
 * Writes a bone's whole turn (preset, sliders and hand together) as the hand edit that gives it, limited.
 * Trap: the limit is on the WHOLE turn from rest, and a preset may already be past it (a lying dog's hocks).
 * The limit then widens to where the preset is: the hand can ease the joint back, never push it further.
 */
function putTurn(pose: PoseDocument, base: PoseDeltas, bone: string, whole: Quat, owner: 'fk' | 'ik'): { pose: PoseDocument; atStop: boolean } {
  const under = base[bone] ?? IDENTITY_QUAT;
  const limited = limitTurn(normalizeQuat(whole), Math.max(RIG_JOINTS[bone]?.limitDeg ?? DEFAULT_LIMIT_DEG, quatAngleDeg(under)));
  const edit = normalizeQuat(multiplyQuat(limited.turn, conjugateQuat(under)));
  const { [bone]: _before, ...others } = pose.edits ?? {};
  return { pose: { ...pose, edits: Math.abs(edit[3]) > NO_TURN ? others : { ...others, [bone]: { fkDelta: edit, owner } } }, atStop: limited.atStop };
}

const startOf = (pose: PoseDocument | null): PoseDocument => pose ?? { ...POSE_VERSIONS };
export const isLocked = (pose: PoseDocument | null, chainId: string): boolean => pose?.contacts?.[chainId]?.contact === 'locked';

function withoutContact(pose: PoseDocument, chainId: string): PoseDocument {
  if (!pose.contacts?.[chainId]) return pose;
  const { [chainId]: _gone, ...others } = pose.contacts;
  return { ...pose, contacts: others };
}

/** A joint turned by hand is an explicit edit, and a solver never overwrites one (spec §04): its paw's lock is let go. */
function unlockChainsOf(pose: PoseDocument, bone: string): PoseDocument {
  let next = pose;
  for (const [id, chain] of Object.entries(RIG_CHAINS)) if (chain.bones.includes(bone) || chain.tip === bone) next = withoutContact(next, id);
  return next;
}

/** Where a bone points at rest, from its joint to its tip (rigJoints.ts), in model axes; a leaf points on from its parent. */
function restAxis(skeleton: SkeletonData, frame: PoseFrame, joint: number): Vec3 {
  const named = frame.index.get(RIG_JOINTS[skeleton.names[joint]]?.tip ?? '');
  const tip = named ?? skeleton.parents.indexOf(joint);
  if (tip >= 0) return unitOf(sub(at(frame.rest, tip), at(frame.rest, joint)), [0, 0, 1]);
  const parent = skeleton.parents[joint];
  return parent < 0 ? [0, 0, 1] : unitOf(sub(at(frame.rest, joint), at(frame.rest, parent)), [0, 0, 1]);
}

/** Where the bone points now (model axes, unit length): what Rotate joints swings with the pointer. */
export function boneAxis(skeleton: SkeletonData, frame: PoseFrame, bone: string): Vec3 {
  const joint = frame.index.get(bone);
  return joint === undefined ? [0, 0, 1] : rotateVec(frame.turns[joint], restAxis(skeleton, frame, joint));
}

/**
 * Rotate joints: turns one bone by `worldTurn`, a turn in the world's axes about the bone's own joint, on top
 * of where it is. Output: the new pose, and whether the joint is at its stop.
 * Side effects on the pose: a locked paw of that limb is let go; every other locked paw is planted again.
 */
export function rotateJoint(skeleton: SkeletonData, pose: PoseDocument | null, bone: string, worldTurn: Quat): { pose: PoseDocument; atStop: boolean } {
  const start = startOf(pose);
  const frame = measurePose(skeleton, start);
  const joint = frame.index.get(bone);
  if (joint === undefined) return { pose: start, atStop: false };
  const above = skeleton.parents[joint] < 0 ? IDENTITY_QUAT : frame.turns[skeleton.parents[joint]];
  const own = multiplyQuat(conjugateQuat(above), multiplyQuat(worldTurn, above));
  const put = putTurn(unlockChainsOf(start, bone), composeBase(start), bone, multiplyQuat(own, composePose(start)[bone] ?? IDENTITY_QUAT), 'fk');
  return { pose: holdContacts(skeleton, put.pose), atStop: put.atStop };
}

/** A bone's turn split into its twist about `axis` and the swing that is left: turn = swing × twist. */
function splitTwist(turn: Quat, axis: Vec3): { swing: Quat; twistDeg: number } {
  const along = dot(turn, axis);
  const twist: Quat = Math.hypot(along, turn[3]) < 1e-9 ? IDENTITY_QUAT : normalizeQuat([axis[0] * along, axis[1] * along, axis[2] * along, turn[3]]);
  let twistDeg = (2 * Math.atan2(along, turn[3]) * 180) / Math.PI;
  if (twistDeg > 180) twistDeg -= 360;
  if (twistDeg <= -180) twistDeg += 360;
  return { swing: multiplyQuat(turn, conjugateQuat(twist)), twistDeg };
}

/** How far the bone is twisted about its own length from rest, degrees (−180…180): what the Twist slider shows. */
export function readTwistDeg(skeleton: SkeletonData, pose: PoseDocument | null, bone: string): number {
  const frame = measurePose(skeleton, pose);
  const joint = frame.index.get(bone);
  return joint === undefined ? 0 : splitTwist(composePose(pose)[bone] ?? IDENTITY_QUAT, restAxis(skeleton, frame, joint)).twistDeg;
}

/** Sets the bone's twist about its own length, keeping where it points. The same side effects as rotateJoint. */
export function setTwistDeg(skeleton: SkeletonData, pose: PoseDocument | null, bone: string, twistDeg: number): { pose: PoseDocument; atStop: boolean } {
  const start = startOf(pose);
  const frame = measurePose(skeleton, start);
  const joint = frame.index.get(bone);
  if (joint === undefined) return { pose: start, atStop: false };
  const axis = restAxis(skeleton, frame, joint);
  const { swing } = splitTwist(composePose(start)[bone] ?? IDENTITY_QUAT, axis);
  const put = putTurn(unlockChainsOf(start, bone), composeBase(start), bone, multiplyQuat(swing, quatFromAxisDeg(axis, twistDeg)), 'fk');
  return { pose: holdContacts(skeleton, put.pose), atStop: put.atStop };
}

/**
 * Two-bone IK (spec §03 "Analytic two-bone IK"): where the middle joint and the end go so the end is at
 * `target`, the bone lengths kept and the middle bent toward `pole`. Input: the three joints now, the target,
 * the pole direction. Output: the new middle and end, and whether the target was within reach.
 * A target too far or too near is clamped along its own direction: never NaN, never a stretched bone.
 */
export function solveTwoBone(root: Vec3, mid: Vec3, end: Vec3, target: Vec3, pole: Vec3): { mid: Vec3; end: Vec3; reached: boolean } {
  const upper = lengthOf(sub(mid, root)), lower = lengthOf(sub(end, mid));
  const to = sub(target, root);
  const want = lengthOf(to);
  const nearest = Math.abs(upper - lower) + (upper + lower) * REACH_KEEP, furthest = (upper + lower) * (1 - REACH_KEEP);
  const reach = Math.min(furthest, Math.max(nearest, want));
  const along = unitOf(to, unitOf(sub(end, root), [0, -1, 0]));
  // The bend is square to the limb's line, on the pole's side. A pole along the line gives no side: take any.
  const lean = add(pole, along, -dot(pole, along));
  const side = unitOf(lean, unitOf(Math.abs(along[1]) < 0.9 ? [along[2], 0, -along[0]] : [0, along[2], -along[1]], [1, 0, 0]));
  const cos = Math.min(1, Math.max(-1, (upper * upper + reach * reach - lower * lower) / (2 * upper * reach)));
  const sin = Math.sqrt(1 - cos * cos);
  return { mid: add(add(root, along, upper * cos), side, upper * sin), end: add(root, along, reach), reached: want >= nearest && want <= furthest };
}

/**
 * Solves one limb so its tip is at `target` (model metres, before the lift) and writes the result as `ik`
 * edits on its three bones. The knee bends the way it does at rest, carried round with the body (the pole is
 * fixed per limb, never chosen by the drag). Output: the pose, and whether the tip got there once the joint
 * limits had their say.
 */
function solveChain(skeleton: SkeletonData, pose: PoseDocument, chainId: string, target: Vec3): { pose: PoseDocument; reached: boolean } {
  const chain = RIG_CHAINS[chainId];
  const frame = measurePose(skeleton, pose);
  const joints = chain ? [...chain.bones, chain.tip].map((bone) => frame.index.get(bone)) : [];
  if (!chain || joints.some((joint) => joint === undefined)) return { pose, reached: true };
  const [root, mid, foot, tip] = joints as number[];
  const [rootAt, midAt, footAt] = [at(frame.positions, root), at(frame.positions, mid), at(frame.positions, foot)];
  // The foot keeps the way it faces, so the ankle goes to where that puts it under the asked-for tip.
  const ankle = sub(target, sub(at(frame.positions, tip), footAt));
  const above = skeleton.parents[root] < 0 ? IDENTITY_QUAT : frame.turns[skeleton.parents[root]];
  const [restRoot, restMid, restFoot] = [at(frame.rest, root), at(frame.rest, mid), at(frame.rest, foot)];
  const restLine = unitOf(sub(restFoot, restRoot), [0, -1, 0]);
  const restBend = sub(restMid, restRoot);
  const pole = rotateVec(above, unitOf(add(restBend, restLine, -dot(restBend, restLine)), [0, 0, 1]));
  const solved = solveTwoBone(rootAt, midAt, footAt, ankle, pole);

  const rootTurn = quatBetween(sub(midAt, rootAt), sub(solved.mid, rootAt));
  const midTurn = quatBetween(rotateVec(rootTurn, sub(footAt, midAt)), sub(solved.end, solved.mid));
  const rootWhole = multiplyQuat(rootTurn, frame.turns[root]);
  const midWhole = multiplyQuat(midTurn, multiplyQuat(rootTurn, frame.turns[mid]));
  const base = composeBase(pose);
  let next = putTurn(pose, base, chain.bones[0], multiplyQuat(conjugateQuat(above), rootWhole), 'ik').pose;
  next = putTurn(next, base, chain.bones[1], multiplyQuat(conjugateQuat(rootWhole), midWhole), 'ik').pose;
  next = putTurn(next, base, chain.bones[2], multiplyQuat(conjugateQuat(midWhole), frame.turns[foot]), 'ik').pose;
  const landed = at(measurePose(skeleton, next).positions, tip);
  const limb = lengthOf(sub(midAt, rootAt)) + lengthOf(sub(footAt, midAt));
  return { pose: next, reached: solved.reached && lengthOf(sub(landed, target)) <= limb * REACH_TOL };
}

const targetOf = (pose: PoseDocument, chainId: string, unit: number): Vec3 | null => {
  const norm = isLocked(pose, chainId) ? readVec3(pose.contacts![chainId].targetNorm) : null;
  return norm && [norm[0] * unit, norm[1] * unit, norm[2] * unit];
};

/** Plants every locked paw again on its place: call after anything that moved the body under it. */
function holdContacts(skeleton: SkeletonData, pose: PoseDocument): PoseDocument {
  const unit = measurePoseUnit(skeleton);
  let next = pose;
  for (const chainId of Object.keys(pose.contacts ?? {})) {
    const target = targetOf(pose, chainId, unit);
    if (target) next = solveChain(skeleton, next, chainId, target).pose;
  }
  return next;
}

/**
 * Drag paws: pulls a paw or the head (a chain id of RIG_CHAINS) to `target`, model metres before the lift.
 * Output: the new pose, and whether the target was reached. A locked paw that is dragged is locked where it lands.
 */
export function dragTarget(skeleton: SkeletonData, pose: PoseDocument | null, chainId: string, target: Vec3): { pose: PoseDocument; reached: boolean } {
  const solved = solveChain(skeleton, startOf(pose), chainId, target);
  return isLocked(solved.pose, chainId) ? { ...solved, pose: lockPaw(skeleton, solved.pose, chainId, true) } : solved;
}

/** Drag paws, the body: moves the whole dog by `byM` (model metres) from where this pose has it; locked paws stay planted. */
export function moveBody(skeleton: SkeletonData, pose: PoseDocument | null, byM: Vec3): PoseDocument {
  const start = startOf(pose);
  const unit = measurePoseUnit(skeleton);
  const from = readVec3(start.bodyMoveNorm) ?? [0, 0, 0];
  return holdContacts(skeleton, { ...start, bodyMoveNorm: [from[0] + byM[0] / unit, from[1] + byM[1] / unit, from[2] + byM[2] / unit] });
}

/** Locks a paw to where it is now, or lets it go. A locked paw stays there while the body or a joint above it moves. */
export function lockPaw(skeleton: SkeletonData, pose: PoseDocument | null, chainId: string, locked: boolean): PoseDocument {
  const start = startOf(pose);
  const frame = measurePose(skeleton, start);
  const tip = frame.index.get(RIG_CHAINS[chainId]?.tip ?? '');
  if (!locked || tip === undefined) return withoutContact(start, chainId);
  const place = at(frame.positions, tip);
  return { ...start, contacts: { ...start.contacts, [chainId]: { frame: CONTACT_FRAME, targetNorm: [place[0] / frame.unit, place[1] / frame.unit, place[2] / frame.unit], contact: 'locked' } } };
}

/** The locked paws that are not on their place (the body was pulled too far): chain id and the place, model metres. */
export function findUnreached(skeleton: SkeletonData, pose: PoseDocument | null): { chainId: string; target: Vec3 }[] {
  if (!pose?.contacts) return [];
  const frame = measurePose(skeleton, pose);
  return Object.keys(pose.contacts).flatMap((chainId) => {
    const target = targetOf(pose, chainId, frame.unit);
    const chain = RIG_CHAINS[chainId];
    const joints = chain ? [chain.bones[0], chain.bones[1], chain.bones[2], chain.tip].map((bone) => frame.index.get(bone)) : [];
    if (!target || joints.some((joint) => joint === undefined)) return [];
    const [root, mid, foot, tip] = (joints as number[]).map((joint) => at(frame.positions, joint));
    return lengthOf(sub(tip, target)) > (lengthOf(sub(mid, root)) + lengthOf(sub(foot, mid))) * REACH_TOL ? [{ chainId, target }] : [];
  });
}

/** A turn seen in a mirror across the dog's middle (the plane X = 0). */
const mirrorTurn = (turn: Quat): Quat => [turn[0], -turn[1], -turn[2], turn[3]];

/**
 * Mirror: the bones and locks of side `from` are copied to the other side, mirrored; the middle of the dog is
 * left as it is. It copies where each bone IS (preset, sliders and hand), so a raised right paw becomes a
 * raised left paw even when the preset raised it. No skeleton needed: turns are in model axes on every breed.
 */
export function mirrorPose(pose: PoseDocument | null, from: Side): PoseDocument {
  const start = startOf(pose);
  const whole = composePose(start);
  const base = composeBase(start);
  const sources = new Set(Object.keys(whole).flatMap((bone) => (sideOf(bone) === from ? [bone] : sideOf(bone) ? [mirrorId(bone)] : [])));
  let next = start;
  for (const bone of sources) {
    const other = mirrorId(bone);
    const { [other]: _before, ...others } = next.edits ?? {};
    const edit = normalizeQuat(multiplyQuat(mirrorTurn(whole[bone] ?? IDENTITY_QUAT), conjugateQuat(base[other] ?? IDENTITY_QUAT)));
    next = { ...next, edits: Math.abs(edit[3]) > NO_TURN ? others : { ...others, [other]: { fkDelta: edit, owner: start.edits?.[bone]?.owner ?? 'fk' } } };
  }
  for (const chainId of Object.keys(RIG_CHAINS).filter((id) => sideOf(id) === from)) {
    const place = isLocked(start, chainId) ? readVec3(start.contacts![chainId].targetNorm) : null;
    next = place ? { ...next, contacts: { ...next.contacts, [mirrorId(chainId)]: { frame: CONTACT_FRAME, targetNorm: [-place[0], place[1], place[2]], contact: 'locked' } } } : withoutContact(next, mirrorId(chainId));
  }
  return next;
}

/** Reset the selected joint: its hand edit goes (and the body's move, for the body bone); its paw's lock is let go. */
export function resetJoint(skeleton: SkeletonData, pose: PoseDocument | null, bone: string): PoseDocument {
  const { edits, ...rest } = unlockChainsOf(startOf(pose), bone);
  const { [bone]: _gone, ...others } = edits ?? {};
  const next: PoseDocument = { ...rest, edits: others };
  if (bone === BODY_BONE) delete next.bodyMoveNorm;
  return holdContacts(skeleton, next);
}

/** Reset all to the preset: every hand edit, lock and body move goes; the preset and the sliders stay. */
export function resetEdits(pose: PoseDocument | null): PoseDocument {
  const { edits: _edits, contacts: _contacts, bodyMoveNorm: _move, ...kept } = startOf(pose);
  return kept;
}

/** True if the pose holds anything made by hand. */
export const hasEdits = (pose: PoseDocument | null): boolean =>
  Object.keys(pose?.edits ?? {}).length > 0 || Object.keys(pose?.contacts ?? {}).length > 0 || pose?.bodyMoveNorm != null;
