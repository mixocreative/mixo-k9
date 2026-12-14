// The CPU copy of one breed mesh, as the evaluator reads it (spec §08A `BreedLoadResult`: "CPU mesh data for the
// evaluator"). Plain typed arrays, so it crosses to the export worker and runs in Node unchanged.
// Made by src/assets/readBreedMesh.ts; read by src/engine/evaluateGeometry.ts and src/engine/pose/.

/** Quaternion as glTF stores it: [x, y, z, w]. */
export type Quat = [number, number, number, number];

export interface SkeletonData {
  /** Joint names in skin order: `joints` in MeshData index into this. */
  names: string[];
  /** Index of each joint's parent joint, or -1 for a root. */
  parents: number[];
  /** Joint numbers with every parent before its children, so one pass can chain world transforms. */
  order: number[];
  /** Rest translation (3 per joint), rotation (4 per joint, xyzw) and scale (3 per joint), in the parent's frame. */
  restT: Float32Array;
  restR: Float32Array;
  restS: Float32Array;
  /** 16 per joint, column-major: model space to the joint's rest space. */
  inverseBinds: Float32Array;
  /** World matrix and world rotation of whatever sits above the root joints (the armature node). */
  parentMatrix: Float32Array;
  parentRotation: Quat;
}

export interface MeshData {
  /** x, y, z per vertex, metres, authored rest, no morph applied. */
  positions: Float32Array;
  indices: Uint32Array;
  /** Authored r, g, b per vertex in linear light, or null if the mesh has no COLOR_0. */
  colours: Float32Array | null;
  /** Four joint numbers and four weights per vertex. Weights may not sum to exactly 1 (a quantised LOD). */
  joints: Uint16Array;
  weights: Float32Array;
  /** Shape keys by their Blender name (manifest `shapeKeys`); `deltas` is x, y, z per vertex. */
  morphs: { name: string; deltas: Float32Array }[];
  skeleton: SkeletonData;
  /**
   * Places painted on the breed by its author, 0…1 per vertex, by id: the glTF attribute's name in lower case
   * without its leading underscore (Blender's vertex group `region.mark.blaze` leaves k9_panel.py as
   * `_REGION_MARK_BLAZE` and is `region_mark_blaze` here). Absent on a mesh that carries none (the preview LOD).
   */
  regions?: Record<string, Float32Array>;
}
