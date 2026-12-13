// Turns a pose document (spec §04) into one rotation per bone: the preset's bone turns first, then the slider
// edits on top (the pose-solve order "body preset → slider edits"). Pure.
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
}

/** Bone id to its turn from rest, in MODEL axes at rest (see solveSkeleton for how it reaches the bone). */
export type PoseDeltas = Record<string, Quat>;

const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value));

/**
 * Input: a pose document, or null for the rest pose. Output: the turn of every bone that moves.
 * A control the rig does not have and a malformed bone turn are skipped (an older app opening a newer pose, a
 * hand-edited file); a value past a slider's end is clamped, never NaN.
 * Trap: a slider turns its bones ON TOP of the preset's turn (control × preset), so "head turn" on a sitting
 * dog turns the sitting head; it does not put the head back to rest first.
 */
export function composePose(pose: PoseDocument | null): PoseDeltas {
  const deltas: PoseDeltas = {};
  for (const [bone, override] of Object.entries(pose?.overrides ?? {})) {
    // A pose can come from an opened file, and the schema only says an override is an object: check the four numbers.
    const turn = override?.fkDelta;
    if (Array.isArray(turn) && turn.length === 4 && turn.every(Number.isFinite)) deltas[bone] = normalizeQuat(turn);
  }
  for (const [id, value] of Object.entries(pose?.controls ?? {})) {
    const control = RIG_CONTROLS[id];
    if (!control || !Number.isFinite(value)) continue;
    const amount = clamp(value, control.min, control.max);
    for (const turn of control.turns) {
      deltas[turn.bone] = multiplyQuat(quatFromAxisDeg(turn.axis, turn.deg * amount), deltas[turn.bone] ?? IDENTITY_QUAT);
    }
  }
  return deltas;
}
