// Fits one catalogue ear or tail part to a breed (DECISIONS D-PARTS-1, spec §04B): root on the breed's chain
// root, sized by chain length, mirrored for the right side, and posed by the breed's bones. Pure.
import type { MeshData, SkeletonData } from '../../contracts/meshData';
import { evaluateGeometry } from '../evaluateGeometry';
import { findOwnSkin } from './cutOwnSkin';

export type PartSide = 'L' | 'R' | 'centre';

/** A part in one breed's rest space, with what posing it needs. Made once per breed mesh, part and side. */
export interface FittedPart {
  /** The part's solid, moved and sized onto the breed. Its `joints` still number the PART's own joints. */
  mesh: MeshData;
  /** The breed's joint number for each of the part's joints. */
  bones: number[];
  /** Where each of the part's joints sits on the breed at rest (3 per joint). */
  pivots: Float32Array;
  /** The breed's skin this part replaces: 1 per body vertex the chain's bones hold. */
  own: Uint8Array;
  /** How far each of the breed's morphs moves that skin on average (3 per morph): the part goes with it. */
  morphShifts: Float32Array;
}

/**
 * A joint's place at rest in model space, from its inverse bind matrix.
 * Trap: reads the matrix as a turn and a move. A rig exported with a scaled bone would land elsewhere.
 */
export function readJointHead(skeleton: SkeletonData, joint: number): [number, number, number] {
  const m = skeleton.inverseBinds.subarray(joint * 16, joint * 16 + 16);
  return [0, 1, 2].map((row) => -(m[row * 4] * m[12] + m[row * 4 + 1] * m[13] + m[row * 4 + 2] * m[14])) as [number, number, number];
}

/** The length of a chain, joint to joint. Trap: the last bone's own length is not in it (a GLB has no bone tails). */
function measureChain(heads: number[][]): number {
  return heads.slice(1).reduce((sum, head, i) => sum + Math.hypot(head[0] - heads[i][0], head[1] - heads[i][1], head[2] - heads[i][2]), 0);
}

/**
 * Input: a part's solid as authored (the master rig's space, the LEFT ear or the tail, joints named as its
 * chain), the breed mesh it goes on, and the side. Output: the fitted part, or null if the breed lacks a bone.
 * The part's root joint lands on the breed's; its size is the breed's chain length over the part's own, both
 * measured joint to joint; it is never turned (a part brings its own carriage). The right side is the left
 * mirrored in X, with its triangles turned over so they still face out.
 * shortcut: `lengthReferenceM` in the item counts the last bone to its tip, which a GLB does not carry, so
 * both lengths are read from the two skeletons instead. The ratio differs only if a breed's last bone is
 * unusually long or short.
 */
export function fitPart(part: MeshData, body: MeshData, side: PartSide): FittedPart | null {
  const mirror = side === 'R' ? -1 : 1;
  const names = part.skeleton.names.map((name) => (side === 'R' ? name.replace(/\.L$/, '.R') : name));
  const bones = names.map((name) => body.skeleton.names.indexOf(name));
  if (bones.length === 0 || bones.includes(-1)) return null;

  const partHeads = names.map((_, joint) => readJointHead(part.skeleton, joint));
  const breedHeads = bones.map((bone) => readJointHead(body.skeleton, bone));
  const root = part.skeleton.parents.indexOf(-1);
  const scale = bones.length > 1 ? measureChain(breedHeads) / measureChain(partHeads) : 1;
  const place = (out: Float32Array, at: number, x: number, y: number, z: number) => {
    out[at] = breedHeads[root][0] + mirror * scale * (x - partHeads[root][0]);
    out[at + 1] = breedHeads[root][1] + scale * (y - partHeads[root][1]);
    out[at + 2] = breedHeads[root][2] + scale * (z - partHeads[root][2]);
  };
  const positions = new Float32Array(part.positions.length);
  for (let at = 0; at < positions.length; at += 3) place(positions, at, part.positions[at], part.positions[at + 1], part.positions[at + 2]);
  const pivots = new Float32Array(bones.length * 3);
  partHeads.forEach((head, joint) => place(pivots, joint * 3, head[0], head[1], head[2]));
  const indices = Uint32Array.from(part.indices);
  if (mirror < 0) for (let t = 0; t < indices.length; t += 3) [indices[t + 1], indices[t + 2]] = [indices[t + 2], indices[t + 1]];

  const own = findOwnSkin(body, bones);
  const ownCount = own.reduce((count, flag) => count + flag, 0);
  const morphShifts = new Float32Array(body.morphs.length * 3);
  body.morphs.forEach((morph, i) => {
    for (let vertex = 0; vertex < own.length; vertex++) {
      if (own[vertex]) for (let axis = 0; axis < 3; axis++) morphShifts[i * 3 + axis] += morph.deltas[vertex * 3 + axis] / ownCount;
    }
  });
  return { mesh: { ...part, positions, indices, colours: null, morphs: [] }, bones, pivots, own, morphShifts };
}

/**
 * Input: a fitted part, the breed's skin matrices for the pose (solveSkeleton), its morph weights and the floor
 * lift. Output: the part's posed vertices in metres. No side effects.
 * Each of the part's joints takes its breed bone's turn, about the part's OWN joint: the root joint is the
 * breed's, so the part follows the body, and the joints after it are chained from there.
 * Trap: do not skin the part with the breed's matrices as they are. The breed's ear.02 or tail.03 sits where
 * the breed's own ear hangs or tail points; turned about that, an erect ear or a curled tail swings off its base.
 * shortcut: fit moves skin, not joints (evaluateGeometry), so the part is moved by the average morph shift of
 * the skin it replaces and is not resized. Replace with the fitted chain when packages ship joint offsets.
 */
export function posePart(fitted: FittedPart, skinMatrices: Float32Array, morphWeights: ArrayLike<number>, liftM: number): Float32Array {
  const { bones, pivots, morphShifts } = fitted;
  const { parents, order } = fitted.mesh.skeleton;
  const shift = [0, 1, 2].map((axis) => Array.from(morphWeights).reduce((sum, weight, i) => sum + weight * (morphShifts[i * 3 + axis] ?? 0), 0));
  const matrices = new Float32Array(bones.length * 16);
  const posed = new Float32Array(bones.length * 3); // each joint's place in the pose, before the morph shift
  const turn = (m: Float32Array, at: number, x: number, y: number, z: number) =>
    [m[at] * x + m[at + 4] * y + m[at + 8] * z, m[at + 1] * x + m[at + 5] * y + m[at + 9] * z, m[at + 2] * x + m[at + 6] * y + m[at + 10] * z];

  for (const joint of order) {
    const [from, to, parent] = [bones[joint] * 16, joint * 16, parents[joint]];
    const pivot = [pivots[joint * 3], pivots[joint * 3 + 1], pivots[joint * 3 + 2]];
    matrices.set(skinMatrices.subarray(from, from + 12), to);
    matrices[to + 15] = 1;
    if (parent < 0) {
      const turned = turn(skinMatrices, from, pivot[0], pivot[1], pivot[2]);
      for (let axis = 0; axis < 3; axis++) posed[joint * 3 + axis] = turned[axis] + skinMatrices[from + 12 + axis];
    } else {
      const reach = turn(matrices, parent * 16, pivot[0] - pivots[parent * 3], pivot[1] - pivots[parent * 3 + 1], pivot[2] - pivots[parent * 3 + 2]);
      for (let axis = 0; axis < 3; axis++) posed[joint * 3 + axis] = posed[parent * 3 + axis] + reach[axis];
    }
    // x → posed joint + turn × (x + shift − pivot)
    const back = turn(matrices, to, shift[0] - pivot[0], shift[1] - pivot[1], shift[2] - pivot[2]);
    for (let axis = 0; axis < 3; axis++) matrices[to + 12 + axis] = posed[joint * 3 + axis] + back[axis];
  }
  return evaluateGeometry(fitted.mesh, { morphWeights: [], skinMatrices: matrices, liftM });
}
