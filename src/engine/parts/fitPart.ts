// Fits one catalogue ear or tail part to a breed (DECISIONS D-PARTS-1, D-PARTS-2, spec §04B): root on the hole
// the breed's own ear or tail leaves, sized by chain length, mirrored for the right side, and posed by the
// breed's bones. Pure.
import type { MeshData, SkeletonData } from '../../contracts/meshData';
import { evaluateGeometry } from '../evaluateGeometry';
import { SOCKET_TAG } from '../limits';
import { cutOwnSkin, findOwnSkin } from './cutOwnSkin';
import { findOpenRims, matchRing } from './socketRing';

export type PartSide = 'L' | 'R' | 'centre';

/** A part in one breed's rest space, with what posing it needs. Made once per breed mesh, part and side. */
export interface FittedPart {
  /** The part's solid, moved and sized onto the breed. Its `joints` still number the PART's own joints. */
  mesh: MeshData;
  /** The breed's joint number for each of the part's joints. */
  bones: number[];
  /** Where each of the part's joints sits on the breed at rest (3 per joint). */
  pivots: Float32Array;
  /**
   * The breed's skin this part replaces, cut off the body: 1 per body vertex the chain's bones hold, or on a
   * socket base the socket patch when the part seats on it (else nothing: the part overlaps the closed patch).
   */
  own: Uint8Array;
  /** On a socket base, [body vertex, part vertex] per ring slot: the part's root ring takes the body's posed positions (D-PARTS-3). */
  seat: [number, number][] | null;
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
 * Where a part's root goes on a breed. Input: the body's rest positions, the rim of the hole its own ear or
 * tail leaves (in cutOwnSkin's loop order), and the chain root's joint head. Output: the joint head moved onto
 * the line through the middle of the hole, square to it, no further out than the hole and no deeper than the
 * hole's radius.
 * Why not the joint itself: a breed fitted from the master cage keeps the master's joints, and they do not
 * follow the skin (a greyhound's tail.01 floats 8 cm behind its croup, a bulldog's ear.01 sits above its
 * skull). A part rooted there hangs in the air and the export is two pieces (SOLID-PARTS).
 * Trap: the joint's own depth is kept while it is inside the body, so a breed whose joints are right (the
 * Labrador) wears its parts where it always did, but for the sideways move onto the line.
 */
export function findRootAnchor(positions: Float32Array, rim: readonly number[], jointHead: readonly number[]): [number, number, number] {
  const from = (vertex: number) => [0, 1, 2].map((axis) => positions[vertex * 3 + axis]);
  const centre = [0, 1, 2].map((axis) => rim.reduce((sum, vertex) => sum + positions[vertex * 3 + axis], 0) / rim.length);
  // The cap's own normal: its fan is (centre, rim[i + 1], rim[i]), which faces out of the body.
  const out = [0, 0, 0];
  let radius = 0;
  rim.forEach((vertex, i) => {
    const a = from(rim[(i + 1) % rim.length]).map((value, axis) => value - centre[axis]);
    const b = from(vertex).map((value, axis) => value - centre[axis]);
    out[0] += a[1] * b[2] - a[2] * b[1];
    out[1] += a[2] * b[0] - a[0] * b[2];
    out[2] += a[0] * b[1] - a[1] * b[0];
    radius += Math.hypot(b[0], b[1], b[2]) / rim.length;
  });
  const length = Math.hypot(out[0], out[1], out[2]) || 1;
  const depth = -[0, 1, 2].reduce((sum, axis) => sum + ((jointHead[axis] - centre[axis]) * out[axis]) / length, 0);
  const sunk = Math.min(Math.max(depth, 0), radius);
  return [0, 1, 2].map((axis) => centre[axis] - (out[axis] / length) * sunk) as [number, number, number];
}

/**
 * The skin a part on this chain replaces. Input: the body, the chain's bones. Output: the skin the chain holds
 * (D-PARTS-2), or, if it holds none, the body's socket patch from its own-part tag (D-PARTS-3, base v2: no ear
 * or tail on the base, so nothing is skinned to the chain), and which of the two it is.
 * Trap: the tag decides only where the chain holds nothing. A shipped breed carries the same tag on its own ear,
 * and there the skin stays the rule, so the preview mesh (no tags) cuts what the detail mesh cuts.
 */
function findReplaced(body: MeshData, bones: readonly number[]): { skin: Uint8Array; socket: boolean } {
  const skin = findOwnSkin(body, bones);
  if (skin.some((flag) => flag)) return { skin, socket: false };
  const chain = body.skeleton.names[bones[0]];
  const tag = body.regions?.[chain.startsWith('tail') ? 'region_tail_own' : `region_ear_own_${chain.slice(-1).toLowerCase()}`];
  return tag ? { skin: Uint8Array.from(tag, (value) => (value >= SOCKET_TAG ? 1 : 0)), socket: true } : { skin, socket: false };
}

/**
 * Input: a part's solid as authored (the master rig's space, the LEFT ear or the tail, joints named as its
 * chain), the breed mesh it goes on, and the side. Output: the fitted part, or null if the breed lacks a bone.
 * The part's root joint lands on the hole the breed's own ear or tail leaves (findRootAnchor; on the breed's
 * joint if the chain holds no skin), a tail on the breed's midline; its size is the breed's chain length over
 * the part's own, both measured joint to joint; it is never turned (a part brings its own carriage). The right side is the left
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
  const replaced = findReplaced(body, bones);
  // The longest rim: stray vertices the chain holds elsewhere would leave small holes of their own.
  const rimOf = (skin: Uint8Array) => cutOwnSkin(body.indices, skin).loops.reduce<number[]>((longest, loop) => (loop.length > longest.length ? loop : longest), []);
  const anchorOn = (skin: Uint8Array, jointHead: [number, number, number]) => {
    const rim = rimOf(skin);
    return rim.length > 0 ? findRootAnchor(body.positions, rim, jointHead) : null;
  };
  const anchor = anchorOn(replaced.skin, breedHeads[root]) ?? [...breedHeads[root]];
  // A fitted breed's skin and weights are not mirror-true: its two ear holes sit centimetres apart in height
  // and its tail hole a few millimetres off the middle. Ears go on the mean of the two sides, a tail on the midline.
  if (side === 'centre') anchor[0] = breedHeads[root][0];
  else {
    const across = names.map((name) => body.skeleton.names.indexOf(name.replace(/\.[LR]$/, side === 'R' ? '.L' : '.R')));
    const other = across.includes(-1) ? null : anchorOn(findReplaced(body, across).skin, readJointHead(body.skeleton, across[root]));
    if (other) anchor.forEach((value, axis) => { anchor[axis] = (value + (axis === 0 ? -other[0] : other[axis])) / 2; });
  }
  const place = (out: Float32Array, at: number, x: number, y: number, z: number) => {
    out[at] = anchor[0] + mirror * scale * (x - partHeads[root][0]);
    out[at + 1] = anchor[1] + scale * (y - partHeads[root][1]);
    out[at + 2] = anchor[2] + scale * (z - partHeads[root][2]);
  };
  const positions = new Float32Array(part.positions.length);
  for (let at = 0; at < positions.length; at += 3) place(positions, at, part.positions[at], part.positions[at + 1], part.positions[at + 2]);
  const pivots = new Float32Array(bones.length * 3);
  partHeads.forEach((head, joint) => place(pivots, joint * 3, head[0], head[1], head[2]));
  const indices = Uint32Array.from(part.indices);
  if (mirror < 0) for (let t = 0; t < indices.length; t += 3) [indices[t + 1], indices[t + 2]] = [indices[t + 2], indices[t + 1]];

  // A socket seats only a part with one open root ring of the socket's count (a v2 part); a closed part (the
  // catalogue's v1 parts) stands on the closed patch and the export's union joins them, as on a shipped breed.
  const rims = replaced.socket ? findOpenRims(indices) : [];
  const seat = rims.length === 1 ? matchRing(rimOf(replaced.skin), body.positions, rims[0], positions) : null;
  const own = !replaced.socket || seat ? replaced.skin : new Uint8Array(replaced.skin.length);

  const { skin } = replaced;
  const skinCount = skin.reduce((count, flag) => count + flag, 0);
  const morphShifts = new Float32Array(body.morphs.length * 3);
  body.morphs.forEach((morph, i) => {
    for (let vertex = 0; vertex < skin.length; vertex++) {
      if (skin[vertex]) for (let axis = 0; axis < 3; axis++) morphShifts[i * 3 + axis] += morph.deltas[vertex * 3 + axis] / skinCount;
    }
  });
  return { mesh: { ...part, positions, indices, colours: null, morphs: [] }, bones, pivots, own, seat, morphShifts };
}

/**
 * Input: a fitted part, the breed's skin matrices for the pose (solveSkeleton), its morph weights and the floor
 * lift. Output: the part's posed vertices in metres. No side effects.
 * Each of the part's joints takes its breed bone's turn, about the part's OWN joint: the root joint is the
 * breed's, so the part follows the body, and the joints after it are chained from there.
 * Trap: do not skin the part with the breed's matrices as they are. The breed's ear.02 or tail.03 sits where
 * the breed's own ear hangs or tail points; turned about that, an erect ear or a curled tail swings off its base.
 * shortcut: fit moves the part by the average morph shift of the skin it replaces and does not resize it.
 * The skin matrices are the fitted skeleton's (fit/fitJoints.ts), so the part turns about the same fitted
 * joints as the body; fit the part's own chain to them when a fit must also lengthen an ear or a tail.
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
