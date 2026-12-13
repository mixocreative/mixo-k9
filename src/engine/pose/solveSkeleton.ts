// Turns per-bone pose turns into joint matrices: forward kinematics from the rest skeleton (spec §03 "apply
// rest-relative rotation deltas; keep target rest translations and scales"). Pure.
import type { Quat, SkeletonData } from '../../contracts/meshData';
import { conjugateQuat, multiplyMatrices, multiplyQuat, rotateVec, writeTrsMatrix } from '../math3d';
import type { PoseDeltas } from './composePose';

export interface SolvedSkeleton {
  /** The posed rotation of each joint in its parent's frame (4 per joint, xyzw): what the viewport sets on its bones. */
  localRotations: Float32Array;
  /** Where each joint sits in its parent's frame (3 per joint, metres): its rest offset, plus its move if it has one. */
  localTranslations: Float32Array;
  /** 16 per joint: posed joint world matrix × inverse bind. What skinning multiplies each vertex by. */
  skinMatrices: Float32Array;
  /** 16 per joint: the posed joint's matrix in model space. Its last column is where the joint is, in metres. */
  worldMatrices: Float32Array;
}

/** Bone id to how far its joint is carried from where its parent holds it, metres in MODEL axes (the body move of Drag paws). */
export type PoseMoves = Record<string, readonly [number, number, number]>;

const NO_MOVE = [0, 0, 0] as const;
const readQuat = (array: Float32Array, joint: number): Quat => [array[joint * 4], array[joint * 4 + 1], array[joint * 4 + 2], array[joint * 4 + 3]];

/**
 * Input: the rest skeleton, the pose turns by bone name (a name the skeleton lacks is skipped) and, for Drag
 * paws, the moves by bone name. Output: local rotations, skin and world matrices. No side effects.
 *
 * A pose turn D is written in the model's axes at rest (+X across, +Y up, +Z forward), not in the bone's own
 * axes. So "pitch the thigh 40°" is the same numbers on every breed, whatever roll its bones were given in
 * Blender. It reaches the bone as: local = rest × (W⁻¹ × D × W), W being the bone's rest world rotation.
 * With the parents at rest that leaves the bone at D × W: its rest pose, turned by D about the model's axes.
 * Trap: applying D straight as a local rotation looks right on a bone whose rest axes match the model's and
 * twists every other one.
 */
export function solveSkeleton(skeleton: SkeletonData, deltas: PoseDeltas, moves: PoseMoves = {}): SolvedSkeleton {
  const count = skeleton.names.length;
  const localRotations = new Float32Array(count * 4);
  const skinMatrices = new Float32Array(count * 16);
  const world = new Float32Array(count * 16);
  const local = new Float32Array(16);
  const restWorldRot: Quat[] = new Array(count);
  const posedWorldRot: Quat[] = new Array(count);
  const localTranslations = new Float32Array(count * 3);

  for (const joint of skeleton.order) {
    const parent = skeleton.parents[joint];
    const restR = readQuat(skeleton.restR, joint);
    restWorldRot[joint] = multiplyQuat(parent < 0 ? skeleton.parentRotation : restWorldRot[parent], restR);
    const delta = deltas[skeleton.names[joint]];
    const posed = delta
      ? multiplyQuat(restR, multiplyQuat(conjugateQuat(restWorldRot[joint]), multiplyQuat(delta, restWorldRot[joint])))
      : restR;
    localRotations.set(posed, joint * 4);
    const above = parent < 0 ? skeleton.parentRotation : posedWorldRot[parent];
    posedWorldRot[joint] = multiplyQuat(above, posed);
    // A move is in model axes whatever the parents did; the joint's offset is in its parent's frame, so the move is turned into it.
    const move = moves[skeleton.names[joint]];
    const carried = move ? rotateVec(conjugateQuat(above), move) : NO_MOVE;
    for (let axis = 0; axis < 3; axis++) localTranslations[joint * 3 + axis] = skeleton.restT[joint * 3 + axis] + carried[axis];
    writeTrsMatrix(local, 0, localTranslations, joint * 3, posed, skeleton.restS, joint * 3);
    if (parent < 0) multiplyMatrices(world, joint * 16, skeleton.parentMatrix, 0, local, 0);
    else multiplyMatrices(world, joint * 16, world, parent * 16, local, 0);
    multiplyMatrices(skinMatrices, joint * 16, world, joint * 16, skeleton.inverseBinds, joint * 16);
  }
  return { localRotations, localTranslations, skinMatrices, worldMatrices: world };
}
