// Solves a whole pose document on one breed's skeleton: the bone turns (composePose), the body move scaled to
// this breed, then the joints (solveSkeleton). The one door from a pose to matrices, for the dog on screen, the
// export and the posing tools, so none of them can read a pose differently. Pure.
import type { SkeletonData } from '../../contracts/meshData';
import { IDENTITY_QUAT, multiplyQuat } from '../math3d';
import { composePose, readVec3, type PoseDeltas, type PoseDocument } from './composePose';
import { BODY_BONE } from './rigJoints';
import { solveSkeleton, type SolvedSkeleton } from './solveSkeleton';

const restOf = new WeakMap<SkeletonData, Float32Array>();

/** Where every joint is at rest: x, y, z per joint, model metres. Worked out once per skeleton. */
export function measureRestJoints(skeleton: SkeletonData): Float32Array {
  let rest = restOf.get(skeleton);
  if (!rest) {
    const { worldMatrices } = solveSkeleton(skeleton, {});
    rest = Float32Array.from({ length: skeleton.names.length * 3 }, (_, i) => worldMatrices[Math.floor(i / 3) * 16 + 12 + (i % 3)]);
    restOf.set(skeleton, rest);
  }
  return rest;
}

/**
 * The length saved places are counted in (rigJoints.ts CONTACT_FRAME): how high the pelvis is at rest, metres.
 * So "half a pelvis height forward" is a long way on a Great Dane and a short one on a Dachshund, and a saved
 * pose means the same gesture on both. 1 for a skeleton with no pelvis (a test rig).
 */
export function measurePoseUnit(skeleton: SkeletonData): number {
  const pelvis = skeleton.names.indexOf(BODY_BONE);
  const height = pelvis < 0 ? 0 : measureRestJoints(skeleton)[pelvis * 3 + 1];
  return height > 1e-6 ? height : 1;
}

/**
 * Input: a skeleton, a pose document (null = rest) and, by bone name, turns to make on top of the document's
 * (model axes, like its own: resolveDogState's tail on the floor). Output: its joints, solved.
 */
export function poseSkeleton(skeleton: SkeletonData, pose: PoseDocument | null, onTop: PoseDeltas = {}): SolvedSkeleton {
  const move = readVec3(pose?.bodyMoveNorm);
  const unit = move ? measurePoseUnit(skeleton) : 1;
  const deltas = composePose(pose);
  for (const [bone, turn] of Object.entries(onTop)) deltas[bone] = multiplyQuat(turn, deltas[bone] ?? IDENTITY_QUAT);
  return solveSkeleton(skeleton, deltas, move ? { [BODY_BONE]: [move[0] * unit, move[1] * unit, move[2] * unit] } : {});
}
