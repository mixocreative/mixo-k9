// Measures the shoulder height of the fitted rest dog (spec §04B: shown in cm in the Fit step). Pure.
import type { MeshData } from '../../contracts/meshData';

// The withers sit over the shoulder blades: the highest skin the scapula bones carry.
const WITHERS_BONES = ['scapula.L', 'scapula.R'];

/**
 * Input: a mesh and its morph weights (the fit). Output: metres from the lowest point of the fitted rest dog
 * to the top of its shoulders, or null if the breed has no shoulder-blade bones.
 * shortcut: measured on the skin, not read from the manifest (`shoulderHeightM` is not in packages yet), and
 * there is no shoulder-height scale control. When the manifest carries it, show default × this ratio instead.
 */
export function measureShoulderHeightM(mesh: MeshData, morphWeights: ArrayLike<number>): number | null {
  const withers = WITHERS_BONES.map((name) => mesh.skeleton.names.indexOf(name)).filter((joint) => joint >= 0);
  if (withers.length === 0) return null;
  let [top, floor] = [-Infinity, Infinity];
  for (let vertex = 0; vertex < mesh.positions.length / 3; vertex++) {
    let y = mesh.positions[vertex * 3 + 1];
    mesh.morphs.forEach((morph, i) => { y += morph.deltas[vertex * 3 + 1] * (morphWeights[i] ?? 0); });
    if (y < floor) floor = y;
    // A vertex belongs to the bone that pulls it hardest; glTF lists a vertex's joints strongest first only by
    // convention, so the four are compared.
    let strongest = vertex * 4;
    for (let k = vertex * 4 + 1; k < vertex * 4 + 4; k++) if (mesh.weights[k] > mesh.weights[strongest]) strongest = k;
    if (withers.includes(mesh.joints[strongest]) && y > top) top = y;
  }
  return Number.isFinite(top) ? top - floor : null;
}
