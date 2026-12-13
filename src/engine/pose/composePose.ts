// Turns a pose document (spec §04) into one rotation per bone: the preset's bone turns first, then the slider
// edits on top, then the turns made by hand (the pose-solve order "body preset → slider edits → manual edits"). Pure.
import type { Quat } from '../../contracts/meshData';
import { IDENTITY_QUAT, multiplyQuat, normalizeQuat, quatFromAxisDeg } from '../math3d';
import { RIG_CONTROLS } from './rigControls';

/** The parts of a pose document this evaluator reads (schemas/pose.schema.json). */
export interface PoseDocument {
  schemaVersion: string;
  rigVersion: string;
  id?: string;
  /** The preset references (`id@version`) the bone turns below were copied from; a record, not a lookup. */
  layers?: string[];
  controls?: Record<string, number>;
  overrides?: Record<string, { fkDelta: Quat }>;
  /**
   * The turns made by hand in Rotate joints and Drag paws (DECISIONS D-POSE-1), each ON TOP of what the preset
   * and the sliders leave that bone at. `owner` says which tool wrote it last: `fk` a turn of that joint, `ik`
   * a dragged or locked limb. Kept apart from `overrides` so "back to the preset" is deleting this.
   */
  edits?: Record<string, { fkDelta: Quat; owner: 'fk' | 'ik' }>;
  /** How far the whole body was dragged from where the preset holds it, in units of the pelvis's rest height (rigJoints.ts CONTACT_FRAME). */
  bodyMoveNorm?: [number, number, number];
  /** The locked paws by chain id: where each is planted, in the same frame and unit. */
  contacts?: Record<string, { frame: string; targetNorm: [number, number, number]; contact: string }>;
}

/** The versions a pose made in this app is written with. Spread into every pose the app creates. */
export const POSE_VERSIONS = { schemaVersion: '0.1.0', rigVersion: '0.1.0' };

/** Bone id to its turn from rest, in MODEL axes at rest (see solveSkeleton for how it reaches the bone). */
export type PoseDeltas = Record<string, Quat>;

const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value));
// A pose can come from an opened file, and the schema only says a turn is an object: check the four numbers.
const readTurn = (turn: unknown): Quat | null => (Array.isArray(turn) && turn.length === 4 && turn.every(Number.isFinite) ? normalizeQuat(turn as Quat) : null);
/** Three finite numbers from an opened file, or null. */
export const readVec3 = (value: unknown): [number, number, number] | null => (Array.isArray(value) && value.length === 3 && value.every(Number.isFinite) ? (value as [number, number, number]) : null);

/**
 * Input: a pose document, or null for the rest pose. Output: the turn of every bone that moves.
 * A control the rig does not have and a malformed bone turn are skipped (an older app opening a newer pose, a
 * hand-edited file); a value past a slider's end is clamped, never NaN.
 * Trap: a slider turns its bones ON TOP of the preset's turn (control × preset), so "head turn" on a sitting
 * dog turns the sitting head; it does not put the head back to rest first. A hand edit goes on top of both the
 * same way (edit × control × preset), so the sliders still work on a joint that was turned by hand.
 */
export function composePose(pose: PoseDocument | null): PoseDeltas {
  const deltas: PoseDeltas = {};
  for (const [bone, override] of Object.entries(pose?.overrides ?? {})) {
    const turn = readTurn(override?.fkDelta);
    if (turn) deltas[bone] = turn;
  }
  for (const [id, value] of Object.entries(pose?.controls ?? {})) {
    const control = RIG_CONTROLS[id];
    if (!control || !Number.isFinite(value)) continue;
    const amount = clamp(value, control.min, control.max);
    for (const turn of control.turns) {
      deltas[turn.bone] = multiplyQuat(quatFromAxisDeg(turn.axis, turn.deg * amount), deltas[turn.bone] ?? IDENTITY_QUAT);
    }
  }
  for (const [bone, edit] of Object.entries(pose?.edits ?? {})) {
    const turn = readTurn(edit?.fkDelta);
    if (turn) deltas[bone] = multiplyQuat(turn, deltas[bone] ?? IDENTITY_QUAT);
  }
  return deltas;
}
