// Moves a breed's rest joints with its fit (spec §04B "Fit and the skeleton", DECISIONS D-FIT-JOINTS): a morph
// that moves the skin round a joint moves the joint as far, so a pose still turns each limb about its own
// knee, hock or elbow after the legs were shortened or the body lengthened. Pure.
// Why: with the joints left where the default dog has them, a deep bend (a lying dog's hock is 130°) turns the
// skin about a point beside the leg, the skin between the two bones turns inside out, and the export's rebuild
// reads inside-out skin laid over flesh as empty: the paw came off as a second piece (SOLID-PARTS).
import type { MeshData, SkeletonData } from '../../contracts/meshData';
import { conjugateQuat, rotateVec } from '../math3d';
import { measureRestJoints } from '../pose/poseSkeleton';
import type { SolvedSkeleton } from '../pose/solveSkeleton';

const shiftsOf = new WeakMap<MeshData, Float32Array[]>();

/**
 * How far each morph, at weight 1, moves each joint: one array per morph, x, y, z per joint, model metres.
 * Worked out once per mesh. A joint goes with the skin AT the joint, the vertices its bone and its parent's
 * bone share (each counted by the product of the two weights), not with all the skin its bone holds.
 * Trap: the mean of all a bone's skin is wrong for a morph that stretches the bone. A longer shin moves its
 * middle half as far as its lower end, and the knee at its upper end not at all.
 * A root joint has no parent to share with and goes with all its skin; a joint that shares no skin (a bone
 * that holds none) goes with its parent.
 */
function measureJointShifts(mesh: MeshData): Float32Array[] {
  let shifts = shiftsOf.get(mesh);
  if (shifts) return shifts;
  const { joints, weights, morphs, skeleton } = mesh;
  const jointCount = skeleton.names.length;
  // Per vertex slot: the joint and how much this vertex counts for it. Slots that count for nothing are left out.
  const slots: { vertex: number; joint: number; share: number }[] = [];
  const total = new Float64Array(jointCount);
  for (let vertex = 0; vertex * 4 < joints.length; vertex++) {
    const at = vertex * 4;
    const sum = weights[at] + weights[at + 1] + weights[at + 2] + weights[at + 3];
    for (let k = at; k < at + 4; k++) {
      if (weights[k] === 0) continue;
      const parent = skeleton.parents[joints[k]];
      let withParent = parent < 0 ? sum : 0;
      if (parent >= 0) for (let other = at; other < at + 4; other++) if (joints[other] === parent) withParent += weights[other];
      const share = (weights[k] * withParent) / (sum * sum);
      if (share === 0) continue;
      slots.push({ vertex, joint: joints[k], share });
      total[joints[k]] += share;
    }
  }
  shifts = morphs.map(({ deltas }) => {
    const shift = new Float32Array(jointCount * 3);
    for (const { vertex, joint, share } of slots) {
      for (let axis = 0; axis < 3; axis++) shift[joint * 3 + axis] += (deltas[vertex * 3 + axis] * share) / total[joint];
    }
    for (const joint of skeleton.order) {
      const parent = skeleton.parents[joint];
      if (total[joint] === 0 && parent >= 0) shift.copyWithin(joint * 3, parent * 3, parent * 3 + 3);
    }
    return shift;
  });
  shiftsOf.set(mesh, shifts);
  return shifts;
}

/**
 * Input: a mesh and one weight per morph of it. Output: its skeleton with every rest joint moved as the fit
 * moves the skin round it: new rest offsets and new inverse binds, the rest shared with `mesh.skeleton`.
 * With no morph on it is `mesh.skeleton` itself, so the default dog is solved exactly as before.
 * At rest the fitted skeleton skins every vertex to where the morphs alone put it: only a pose shows the difference.
 * Trap: reads a joint's inverse bind as a turn and a move (as readJointHead does). A rig with a scaled bone
 * would have its joints moved the wrong distance.
 */
export function fitJoints(mesh: MeshData, morphWeights: ArrayLike<number>): SkeletonData {
  const { skeleton } = mesh;
  const jointCount = skeleton.names.length;
  const moved = new Float32Array(jointCount * 3);
  let any = false;
  measureJointShifts(mesh).forEach((shift, morph) => {
    const weight = morphWeights[morph] ?? 0;
    if (weight === 0) return;
    any = true;
    for (let i = 0; i < moved.length; i++) moved[i] += shift[i] * weight;
  });
  if (!any) return skeleton;

  const restT = Float32Array.from(skeleton.restT);
  const inverseBinds = Float32Array.from(skeleton.inverseBinds);
  // A model-space step as joint `joint` at rest sees it: the turn of its inverse bind.
  const intoRest = (joint: number, x: number, y: number, z: number) => {
    const m = skeleton.inverseBinds.subarray(joint * 16, joint * 16 + 16);
    return [m[0] * x + m[4] * y + m[8] * z, m[1] * x + m[5] * y + m[9] * z, m[2] * x + m[6] * y + m[10] * z];
  };
  for (let joint = 0; joint < jointCount; joint++) {
    const parent = skeleton.parents[joint];
    const [x, y, z] = [0, 1, 2].map((axis) => moved[joint * 3 + axis] - (parent < 0 ? 0 : moved[parent * 3 + axis]));
    // The rest offset is in the parent's frame: how much further than its parent the joint moved, turned into it.
    const offset = parent < 0 ? rotateVec(conjugateQuat(skeleton.parentRotation), [x, y, z]) : intoRest(parent, x, y, z);
    // The inverse bind takes model space to the joint: the joint is now `moved` further along.
    const back = intoRest(joint, moved[joint * 3], moved[joint * 3 + 1], moved[joint * 3 + 2]);
    for (let axis = 0; axis < 3; axis++) {
      restT[joint * 3 + axis] += offset[axis];
      inverseBinds[joint * 16 + 12 + axis] -= back[axis];
    }
  }
  return { ...skeleton, restT, inverseBinds };
}

/**
 * Where the viewport must put each bone so that its GPU skinning draws what `solved` skins on the CPU.
 * Input: the mesh's own skeleton (the one the GLB on show was loaded with) and the fitted skeleton solved for
 * a pose. Output: 3 per joint, in the parent's frame, for driveDog.
 * Why not `solved.localTranslations`: Babylon keeps the GLB's inverse binds, which know nothing of the fit.
 * A bone drawn at the fitted joint would be skinned from the unfitted bind and the whole limb would jump by the
 * joint's move. So each bone is put where the fitted skin matrix carries the UNFITTED rest joint: there, the
 * GLB's inverse bind and the bone's matrix multiply to the fitted skin matrix exactly.
 * Trap: these are not where the joints are. The posing handles read `solved.worldMatrices` for that.
 */
export function placeViewportBones(own: SkeletonData, solved: SolvedSkeleton): Float32Array {
  const rest = measureRestJoints(own);
  const { skinMatrices: skin, worldMatrices: world } = solved;
  const jointCount = own.names.length;
  const places = new Float32Array(jointCount * 3);
  for (let joint = 0; joint < jointCount; joint++) {
    const [m, x, y, z] = [joint * 16, rest[joint * 3], rest[joint * 3 + 1], rest[joint * 3 + 2]];
    for (let axis = 0; axis < 3; axis++) places[joint * 3 + axis] = skin[m + axis] * x + skin[m + 4 + axis] * y + skin[m + 8 + axis] * z + skin[m + 12 + axis];
  }
  const out = new Float32Array(jointCount * 3);
  for (let joint = 0; joint < jointCount; joint++) {
    const parent = own.parents[joint];
    const above = parent < 0 ? own.parentMatrix : world.subarray(parent * 16, parent * 16 + 16);
    const [x, y, z] = [0, 1, 2].map((axis) => places[joint * 3 + axis] - (parent < 0 ? own.parentMatrix[12 + axis] : places[parent * 3 + axis]));
    // Into the parent's frame: along each of its axes, over that axis' length squared.
    // Trap: not the plain transpose. Exported bones carry a scale a few 1e-5 off one (Blender's armature), and
    // read as a pure turn that put a paw 17 micrometres from the engine's on the second build's Shiba.
    for (let axis = 0; axis < 3; axis++) {
      const [ax, ay, az] = [above[axis * 4], above[axis * 4 + 1], above[axis * 4 + 2]];
      out[joint * 3 + axis] = (ax * x + ay * y + az * z) / (ax * ax + ay * ay + az * az);
    }
  }
  return out;
}
