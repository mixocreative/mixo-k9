// Says whether the hand edits of a pose tipped the dog over: the warning of the Pose step and of the export
// for a dog posed by hand (DECISIONS D-POSE-1). Pure.
import type { MeshData } from '../../contracts/meshData';
import { checkStands } from '../checkStands';
import { STAND_CONTACT_SHARE } from '../limits';
import { resolveDogState } from '../resolveDogState';
import type { PoseDocument } from './composePose';
import { hasEdits, resetEdits } from './editPose';

/**
 * Input: a mesh, its morph weights and a pose. Output: false if the dog stood on its preset and the hand edits
 * made it fall; true if it stands; null if this cannot tell (no hand edits, or the preset itself does not pass
 * checkStands, which a sitting or lying one does not: see the trap there). The caller shows a warning on false
 * only, and for an unedited preset reads the catalogue's own `groundContact.freeStanding`.
 * Trap: the preset must stand FIRMLY, on a floor band half as thick. A sitting preset's front paws hover a few
 * millimetres over the floor, and on one breed (the second build's Toy Poodle) a single paw vertex came inside
 * the band: the preset "stood" on it, and lifting that paw was reported as tipping the dog over.
 * Cost: one or two evaluations of the mesh. Call it when an edit ends, not on every pointer move.
 */
export function checkPoseStands(mesh: MeshData, morphWeights: number[], pose: PoseDocument | null): boolean | null {
  if (!hasEdits(pose)) return null;
  if (checkStands(resolveDogState(mesh, morphWeights, pose).positions, mesh.indices)) return true;
  return checkStands(resolveDogState(mesh, morphWeights, resetEdits(pose)).positions, mesh.indices, STAND_CONTACT_SHARE / 2) ? false : null;
}
