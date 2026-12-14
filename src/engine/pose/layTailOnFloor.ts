// Finds the turn that lays a posed tail on the floor the rest of the dog rests on: one job, for resolveDogState.
// Pure.
// Why: a preset is turns from rest, the same on every breed, and a sit turns the tail up by what a Labrador's
// level tail needs. A tail that hangs at rest (German Shepherd, Bernese, Great Dane) ends far below the dog,
// and "the lowest vertex is on the floor" then stood the print on its tail tip, body 13 mm in the air (of 80).
import type { MeshData, SkeletonData } from '../../contracts/meshData';
import { quatFromAxisDeg } from '../math3d';
import { findOwnSkin } from '../parts/cutOwnSkin';
import type { PoseDeltas } from './composePose';
import { solveSkeleton } from './solveSkeleton';

const TAIL_ROOT = 'tail.01';
const TAIL_BONES = /^tail\./;
/** The scan's step and its end either way, degrees: past level and some way up, never over the dog's back. */
const SCAN_STEP_DEG = 5;
const SCAN_MOST_DEG = 110;
/** As near the floor as the tail is asked to come, a share of the dog's height: a sixth of a millimetre on an 80 mm print. */
const NEAR_FLOOR_SHARE = 0.002;

const tailSkinOf = new WeakMap<MeshData, Uint8Array>();

function readTailSkin(mesh: MeshData): Uint8Array {
  let own = tailSkinOf.get(mesh);
  if (!own) {
    own = findOwnSkin(mesh, mesh.skeleton.names.flatMap((name, joint) => (TAIL_BONES.test(name) ? [joint] : [])));
    tailSkinOf.set(mesh, own);
  }
  return own;
}

/**
 * Input: a mesh, the skeleton its pose was solved on, its posed joints (16 per joint) and its posed vertices
 * (any lift: only differences are read).
 * Output: the turn for poseSkeleton to make on top of the pose, which swings the tail about its root, about the
 * floor's across axis, until its lowest point is level with the lowest point of the rest of the dog. Null when
 * it already is, or the dog has no tail bones. No side effects.
 * Either way round: a dog on its back lifts its tail the other way, so the smaller of the two swings is taken.
 * Trap: when the root itself is on the floor (a dog sitting on its rump) no turn clears it, and the largest
 * lift is a tail pointing at the sky. So the answer is the SMALLEST turn that comes within NEAR_FLOOR_SHARE of
 * the best the scan found.
 * Trap: the tail is turned here as one stiff piece, while the skin blends at its root. The caller still puts
 * the lowest vertex on the floor afterwards; this only has to bring the tail close.
 */
export function findTailLift(mesh: MeshData, skeleton: SkeletonData, worldMatrices: Float32Array, positions: Float32Array): PoseDeltas | null {
  const root = mesh.skeleton.names.indexOf(TAIL_ROOT);
  if (root < 0) return null;
  const tail = readTailSkin(mesh);
  const [rootY, rootZ] = [worldMatrices[root * 16 + 13], worldMatrices[root * 16 + 14]];
  let [floor, top] = [Infinity, -Infinity];
  const fromRoot: number[] = []; // y, z of every tail vertex, from the root
  for (let vertex = 0; vertex < tail.length; vertex++) {
    const [y, z] = [positions[vertex * 3 + 1], positions[vertex * 3 + 2]];
    if (tail[vertex]) fromRoot.push(y - rootY, z - rootZ);
    else if (y < floor) floor = y;
    if (y > top) top = y;
  }
  const lowestAt = (deg: number): number => {
    const [cos, sin] = [Math.cos((deg * Math.PI) / 180), Math.sin((deg * Math.PI) / 180)];
    let lowest = Infinity;
    for (let at = 0; at < fromRoot.length; at += 2) lowest = Math.min(lowest, rootY + fromRoot[at] * cos - fromRoot[at + 1] * sin);
    return lowest;
  };
  if (fromRoot.length === 0 || lowestAt(0) >= floor) return null;

  let best = -Infinity;
  for (let deg = SCAN_STEP_DEG; deg <= SCAN_MOST_DEG; deg += SCAN_STEP_DEG) best = Math.max(best, lowestAt(deg), lowestAt(-deg));
  const enough = Math.min(floor, best - NEAR_FLOOR_SHARE * (top - floor));
  let step = SCAN_STEP_DEG;
  while (lowestAt(step) < enough && lowestAt(-step) < enough) step += SCAN_STEP_DEG;
  const way = lowestAt(step) >= enough ? 1 : -1;
  let [short, reached] = [step - SCAN_STEP_DEG, step];
  for (let pass = 0; pass < 10; pass++) {
    const middle = (short + reached) / 2;
    if (lowestAt(way * middle) < enough) short = middle;
    else reached = middle;
  }

  // The swing is about the floor's +X, as posed. A pose turn is given in the model's axes BEFORE the parent's
  // own turn carries it along (solveSkeleton), so the axis is taken back through that turn: posed parent's
  // inverse, then the parent at rest. Trap: skipping this lifts a sitting dog's tail and buries a rolled one's.
  const parent = skeleton.parents[root];
  if (parent < 0) return { [TAIL_ROOT]: quatFromAxisDeg([1, 0, 0], way * reached) };
  const rest = solveSkeleton(skeleton, {}).worldMatrices;
  const posedRow = [0, 1, 2].map((column) => worldMatrices[parent * 16 + column * 4]); // posed parent's inverse turn of +X
  const axis = [0, 1, 2].map((row) => posedRow[0] * rest[parent * 16 + row] + posedRow[1] * rest[parent * 16 + 4 + row] + posedRow[2] * rest[parent * 16 + 8 + row]);
  return { [TAIL_ROOT]: quatFromAxisDeg([axis[0], axis[1], axis[2]], way * reached) };
}
