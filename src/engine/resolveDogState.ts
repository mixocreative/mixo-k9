// Resolves what the dog looks like right now: fit weights and a pose in, posed vertices and what drives the
// viewport out. The one path both the preview and the export take (R17), so they cannot disagree.
import type { MeshData, SkeletonData } from '../contracts/meshData';
import { evaluateGeometry, findLowestY } from './evaluateGeometry';
import { fitJoints, placeViewportBones } from './fit/fitJoints';
import type { PoseDocument } from './pose/composePose';
import { findTailLift } from './pose/layTailOnFloor';
import { poseSkeleton } from './pose/poseSkeleton';

export interface DogState {
  morphWeights: number[];
  /** The skeleton the pose was solved on: the mesh's, its rest joints moved with the fit (fit/fitJoints.ts). What the posing tools measure on. */
  skeleton: SkeletonData;
  /** 4 per joint (xyzw), in the parent's frame: set on the viewport's bones. */
  localRotations: Float32Array;
  /**
   * 3 per joint, in the parent's frame: where the viewport's bones go. The rest offsets on a default dog, but
   * for a body dragged in Drag paws; on a fitted dog, placeViewportBones says what they are and why.
   */
  localTranslations: Float32Array;
  /** 16 per joint: where each posed joint is, before the lift. What the posing handles are drawn from. */
  worldMatrices: Float32Array;
  /** 16 per joint, from solveSkeleton: what a swapped part is posed with (parts/fitPart.ts). */
  skinMatrices: Float32Array;
  /** How far the whole dog is raised (or lowered, negative) so its lowest point rests on the floor. */
  liftM: number;
  /** The posed, morphed, lifted vertices of `mesh`, metres. */
  positions: Float32Array;
}

/**
 * Input: a mesh, one weight per morph of that mesh, and a pose document (null = rest).
 * Output: the resolved state. No side effects.
 * Paw contact (spec §03, the smallest version): the posed dog is moved straight up or down until its lowest
 * VERTEX is where the rest dog's lowest vertex was, so a sitting dog sits on the floor and a long-legged one
 * does not sink into it. Skin, not bone origins: a lying dog rests on its belly.
 * A tail the pose drove below the rest of the dog is turned up to lie on that floor first (pose/layTailOnFloor.ts),
 * or the dog would stand on its tail tip.
 * Fit moves the joints as well as the skin (fit/fitJoints.ts): the pose is solved on the fitted skeleton.
 * Trap: the floor is measured on the same mesh that is shown or exported. Preview and detail each find their
 * own; reusing the preview's lift for the detail mesh leaves the print a fraction of a millimetre off the floor.
 */
export function resolveDogState(mesh: MeshData, morphWeights: number[], pose: PoseDocument | null): DogState {
  const skeleton = fitJoints(mesh, morphWeights);
  let solved = poseSkeleton(skeleton, pose);
  let positions = evaluateGeometry(mesh, { morphWeights, skinMatrices: solved.skinMatrices, liftM: 0 });
  const tailLift = findTailLift(mesh, skeleton, solved.worldMatrices, positions);
  if (tailLift) {
    // Debt: the posing tools measure the document alone (pose/editPose.ts), so on such a dog the tail's handles
    // sit where the tail would have hung. Fold the lift into measurePose when a second tool needs it.
    solved = poseSkeleton(skeleton, pose, tailLift);
    positions = evaluateGeometry(mesh, { morphWeights, skinMatrices: solved.skinMatrices, liftM: 0 });
  }
  const { localRotations, skinMatrices, worldMatrices } = solved;
  const localTranslations = skeleton === mesh.skeleton ? solved.localTranslations : placeViewportBones(mesh.skeleton, solved);
  const liftM = findLowestY(mesh.positions) - findLowestY(positions);
  for (let at = 1; at < positions.length; at += 3) positions[at] += liftM;
  return { morphWeights, skeleton, localRotations, localTranslations, worldMatrices, skinMatrices, liftM, positions };
}
