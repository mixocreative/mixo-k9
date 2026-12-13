// The reference evaluator (R17, D-EVAL-1): morphs, then skinning, on the CPU. Plain TypeScript over typed
// arrays, so the page (to find the floor), the export worker and Node all run the same code.
// Order (spec §01 "Geometry-evaluation order"): morph weights → skinning → the lift that rests the dog on the floor.
import type { MeshData } from '../contracts/meshData';

export interface EvaluationState {
  /** One weight per entry of `mesh.morphs`, same order. */
  morphWeights: ArrayLike<number>;
  /** 16 per joint, from solveSkeleton. */
  skinMatrices: Float32Array;
  /** Added to every Y after skinning (restOnFloor). */
  liftM: number;
}

/**
 * Input: a mesh and the state to show it in. Output: new x, y, z per vertex in metres; the mesh is not changed.
 * Trap: a vertex's four weights are divided by their sum here. The preview LOD stores them as bytes, so they
 * add up to 254 or 256 as often as 255; unnormalised, the whole dog would shrink or swell by half a percent.
 * shortcut: fit morphs move vertices but not the rest joints (spec §04B wants joint offsets per morph and
 * recomputed inverse binds; the manifest carries none yet). A long-legged dog therefore bends at the authored
 * knee height. Add fitted joints here when packages ship the offsets.
 */
export function evaluateGeometry(mesh: MeshData, state: EvaluationState): Float32Array {
  const { positions, joints, weights, morphs } = mesh;
  const m = state.skinMatrices;
  const out = new Float32Array(positions.length);
  const active = morphs.map((morph, i) => ({ deltas: morph.deltas, weight: state.morphWeights[i] ?? 0 })).filter((morph) => morph.weight !== 0);

  for (let vertex = 0, at = 0; at < positions.length; vertex++, at += 3) {
    let [x, y, z] = [positions[at], positions[at + 1], positions[at + 2]];
    for (const morph of active) {
      x += morph.deltas[at] * morph.weight;
      y += morph.deltas[at + 1] * morph.weight;
      z += morph.deltas[at + 2] * morph.weight;
    }
    let [sx, sy, sz, total] = [0, 0, 0, 0];
    for (let k = vertex * 4; k < vertex * 4 + 4; k++) {
      const weight = weights[k];
      if (weight === 0) continue;
      const j = joints[k] * 16;
      sx += weight * (m[j] * x + m[j + 4] * y + m[j + 8] * z + m[j + 12]);
      sy += weight * (m[j + 1] * x + m[j + 5] * y + m[j + 9] * z + m[j + 13]);
      sz += weight * (m[j + 2] * x + m[j + 6] * y + m[j + 10] * z + m[j + 14]);
      total += weight;
    }
    out[at] = sx / total;
    out[at + 1] = sy / total + state.liftM;
    out[at + 2] = sz / total;
  }
  return out;
}

/** The lowest Y of a list of x, y, z positions. */
export function findLowestY(positions: Float32Array): number {
  let lowest = Infinity;
  for (let at = 1; at < positions.length; at += 3) if (positions[at] < lowest) lowest = positions[at];
  return lowest;
}
