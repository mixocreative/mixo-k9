// The little 3D maths the evaluator needs: quaternions [x, y, z, w] and column-major 4x4 matrices, as glTF
// stores them. Plain numbers, no library, so the same code runs in the page, the worker and Node (D-EVAL-1).
import type { Quat } from '../contracts/meshData';

export const IDENTITY_QUAT: Quat = [0, 0, 0, 1];

/** a then-applied-after b: rotating a vector by the result is rotating by b first, then by a. */
export function multiplyQuat(a: Quat, b: Quat): Quat {
  return [
    a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
    a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
    a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
    a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2],
  ];
}

/** The opposite rotation of a unit quaternion. */
export const conjugateQuat = (q: Quat): Quat => [-q[0], -q[1], -q[2], q[3]];

export function normalizeQuat(q: Quat): Quat {
  const length = Math.hypot(q[0], q[1], q[2], q[3]) || 1;
  return [q[0] / length, q[1] / length, q[2] / length, q[3] / length];
}

/** A turn of `degrees` about a unit axis, right-handed (thumb along the axis, fingers show the turn). */
export function quatFromAxisDeg(axis: readonly [number, number, number], degrees: number): Quat {
  const half = (degrees * Math.PI) / 360;
  const sin = Math.sin(half);
  return [axis[0] * sin, axis[1] * sin, axis[2] * sin, Math.cos(half)];
}

/** Writes the matrix of translation × rotation × scale into `out` at `offset` (16 values, column-major). */
export function writeTrsMatrix(out: Float32Array, offset: number, t: ArrayLike<number>, tAt: number, q: Quat, s: ArrayLike<number>, sAt: number): void {
  const [x, y, z, w] = q;
  const [sx, sy, sz] = [s[sAt], s[sAt + 1], s[sAt + 2]];
  out[offset] = (1 - 2 * (y * y + z * z)) * sx;
  out[offset + 1] = 2 * (x * y + z * w) * sx;
  out[offset + 2] = 2 * (x * z - y * w) * sx;
  out[offset + 3] = 0;
  out[offset + 4] = 2 * (x * y - z * w) * sy;
  out[offset + 5] = (1 - 2 * (x * x + z * z)) * sy;
  out[offset + 6] = 2 * (y * z + x * w) * sy;
  out[offset + 7] = 0;
  out[offset + 8] = 2 * (x * z + y * w) * sz;
  out[offset + 9] = 2 * (y * z - x * w) * sz;
  out[offset + 10] = (1 - 2 * (x * x + y * y)) * sz;
  out[offset + 11] = 0;
  out[offset + 12] = t[tAt];
  out[offset + 13] = t[tAt + 1];
  out[offset + 14] = t[tAt + 2];
  out[offset + 15] = 1;
}

/** out = a × b for two 4x4 matrices held in (possibly the same) arrays at their offsets. `out` must not alias a or b. */
export function multiplyMatrices(out: Float32Array, outAt: number, a: ArrayLike<number>, aAt: number, b: ArrayLike<number>, bAt: number): void {
  for (let column = 0; column < 4; column++) {
    for (let row = 0; row < 4; row++) {
      let sum = 0;
      for (let k = 0; k < 4; k++) sum += a[aAt + k * 4 + row] * b[bAt + column * 4 + k];
      out[outAt + column * 4 + row] = sum;
    }
  }
}
