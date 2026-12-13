// Fixes the print scale from the posed body and makes the millimetre export copy (spec §03A, §07 step 3, D-SCALE-1).
import { MM_PER_M } from '../limits';
import type { Bounds, TriangleMesh } from './triangleMesh';

export type PrintSize =
  | { kind: 'ratio'; oneTo: number }
  | { kind: 'target'; dimension: 'height' | 'length' | 'width'; mm: number };

// glTF frame (spec §03): +Y up, +Z forward, X across. Trap: this table is the only place a dimension gets an
// axis; a breed authored facing another way is wrong at the package check (restBoundsM), not here.
const AXIS_OF = { width: 0, height: 1, length: 2 } as const;

/**
 * Input: the size the person chose, and the bounds in metres of the posed body alone.
 * Output: the scale, a plain ratio (1 = life size). Pure.
 * Throws RangeError for a ratio or target that is not positive, or a target on an axis the body has no extent on.
 * Trap: the bounds are the body without coat, collar or base (D-SCALE-1); those are generated after, at this
 * scale. Measuring them in makes the scale depend on what it scales.
 */
export function resolvePrintScale(size: PrintSize, posedBodyBoundsM: Bounds): number {
  if (size.kind === 'ratio') {
    if (!(size.oneTo > 0)) throw new RangeError(`resolvePrintScale: 1:${size.oneTo} is not a ratio.`);
    return 1 / size.oneTo;
  }
  const axis = AXIS_OF[size.dimension];
  const extentMm = (posedBodyBoundsM.max[axis] - posedBodyBoundsM.min[axis]) * MM_PER_M;
  if (!(size.mm > 0)) throw new RangeError(`resolvePrintScale: a target ${size.dimension} of ${size.mm} mm is not a size.`);
  if (!(extentMm > 0)) throw new RangeError(`resolvePrintScale: the body has no ${size.dimension} to scale to.`);
  return size.mm / extentMm;
}

/**
 * Input: a mesh in metres and the scale. Output: a new mesh in millimetres (metres × scale × 1000); the input
 * is not changed (the triangles are shared, not copied). Trap: call it once, on the export copy. The live scene stays life size in metres.
 */
export function scaleToPrintMm(meshM: TriangleMesh, scale: number): TriangleMesh {
  return { positions: meshM.positions.map((coordM) => coordM * scale * MM_PER_M), indices: meshM.indices };
}
