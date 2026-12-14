// Reads a breed GLB into the CPU mesh the evaluator works on (MeshData). Used by the page for the preview mesh
// and by the export worker for the detail mesh; runs in Node too, so tests read real packages.
import { WebIO, type Accessor, type Node } from '@gltf-transform/core';
import type { MeshData, Quat, SkeletonData } from '../contracts/meshData';

// glTF component types that may be stored normalised: the integer's largest value means 1.
const NORMALISED_MAX: Record<number, number> = { 5120: 127, 5121: 255, 5122: 32767, 5123: 65535 };

/** An accessor's values as floats. Trap: the preview LOD stores colours and weights as normalised bytes. */
function readFloats(accessor: Accessor): Float32Array {
  const array = accessor.getArray()!;
  const max = accessor.getNormalized() ? NORMALISED_MAX[accessor.getComponentType()] : undefined;
  return max ? Float32Array.from(array, (value) => value / max) : Float32Array.from(array);
}

/**
 * Input: the bytes of a GLB. Output: its one skinned mesh as MeshData. Throws Error if the file is not a GLB
 * with exactly one skinned, indexed primitive (a package the app cannot evaluate must not load as half a dog).
 * shortcut: one primitive only. A breed whose body has several materials needs the primitives joined here
 * (and the viewport colouring each); do that when such a package exists.
 */
export async function readBreedMesh(glb: ArrayBuffer): Promise<MeshData> {
  const document = await new WebIO().readBinary(new Uint8Array(glb));
  const node = document.getRoot().listNodes().find((candidate) => candidate.getMesh() && candidate.getSkin());
  const primitives = node?.getMesh()!.listPrimitives() ?? [];
  const [primitive] = primitives;
  const position = primitive?.getAttribute('POSITION');
  const [jointsAccessor, weightsAccessor, indices] = [primitive?.getAttribute('JOINTS_0'), primitive?.getAttribute('WEIGHTS_0'), primitive?.getIndices()];
  if (!node || primitives.length !== 1 || !position || !jointsAccessor || !weightsAccessor || !indices) {
    throw new Error('readBreedMesh: the GLB needs one skinned mesh with one indexed primitive.');
  }

  const colour = primitive.getAttribute('COLOR_0');
  const colourSize = colour?.getElementSize() ?? 3;
  const colourFloats = colour ? readFloats(colour) : null;
  const names = (node.getMesh()!.getExtras().targetNames as string[] | undefined) ?? [];
  const regions = Object.fromEntries(
    primitive.listSemantics().filter((semantic) => semantic.startsWith('_REGION_')).map((semantic) => [semantic.slice(1).toLowerCase(), readFloats(primitive.getAttribute(semantic)!)]),
  );

  return {
    positions: readFloats(position),
    indices: Uint32Array.from(indices.getArray()!),
    // RGB only: a VEC4 colour's alpha is dropped.
    colours: colourFloats && Float32Array.from({ length: (colourFloats.length / colourSize) * 3 }, (_, i) => colourFloats[Math.floor(i / 3) * colourSize + (i % 3)]),
    joints: Uint16Array.from(jointsAccessor.getArray()!),
    weights: readFloats(weightsAccessor),
    morphs: primitive.listTargets().map((target, i) => ({ name: names[i] ?? `morph-${i}`, deltas: readFloats(target.getAttribute('POSITION')!) })),
    skeleton: readSkeleton(node),
    ...(Object.keys(regions).length > 0 ? { regions } : {}),
  };
}

function readSkeleton(meshNode: Node): SkeletonData {
  const skin = meshNode.getSkin()!;
  const joints = skin.listJoints();
  const parents = joints.map((joint) => joints.indexOf(joint.getParentNode()!));
  // Parents before children, whatever order the skin lists its joints in.
  const order: number[] = [];
  const place = (joint: number) => {
    if (order.includes(joint)) return;
    if (parents[joint] >= 0) place(parents[joint]);
    order.push(joint);
  };
  joints.forEach((_, joint) => place(joint));

  // Whatever sits above the root joint (the armature object). Trap: assumed the same for every root joint.
  const above = joints[parents.indexOf(-1)]?.getParentNode();
  return {
    names: joints.map((joint) => joint.getName()),
    parents,
    order,
    restT: Float32Array.from(joints.flatMap((joint) => joint.getTranslation())),
    restR: Float32Array.from(joints.flatMap((joint) => joint.getRotation())),
    restS: Float32Array.from(joints.flatMap((joint) => joint.getScale())),
    inverseBinds: readFloats(skin.getInverseBindMatrices()!),
    parentMatrix: Float32Array.from(above ? above.getWorldMatrix() : [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]),
    parentRotation: (above ? above.getWorldRotation() : [0, 0, 0, 1]) as Quat,
  };
}
