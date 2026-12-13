// Holds the session state that is never saved: the current stage, the dialog over it, and the move log
// (spec §11 "State ownership"). Only goTo (src/stages/goTo.ts) writes the stage, the dialog and the log.
import { create } from 'zustand';
import type { Gate, MoveReason, StageId } from '../stages/registry';

/** One line of the move log: where from, where to, why, and what happened to the person's work. */
export interface MoveLine {
  from: StageId;
  to: StageId;
  reason: MoveReason;
  kept: string;
  discarded: string;
}

/** The diagnostic bundle carries the last 50 moves (spec §01 "Support without a backend"). */
export const MOVE_LOG_MAX = 50;

export interface SessionState {
  /** The stage, mode or job state the person is in. */
  stage: StageId;
  /** The dialog open over it, if any. */
  dialog: StageId | null;
  /** Which gated stages exist. `proceduralCoat` opens when a breed with such a coat is loaded (Gate B on). */
  openGates: readonly Gate[];
  moves: readonly MoveLine[];
  /** The last autosave could not be written (quota, private mode): the status chip says so until one succeeds. */
  autosaveFailed: boolean;
  /** The last view key pressed (Front, Side…): the viewport turns its camera there. A new object each press, so the same view can be asked for twice. */
  viewAsk: { view: ViewName } | null;
}

/** A named look at the dog: from its front, its left side, its back, or from above. */
export type ViewName = 'front' | 'side' | 'back' | 'top';

export const useSession = create<SessionState>(() => ({
  stage: 'boot',
  dialog: null,
  openGates: import.meta.env.DEV ? ['devBuild'] : [],
  moves: [],
  autosaveFailed: false,
  viewAsk: null,
}));

/** A view key was pressed. Not a stage move: the stage, and the person's work, stay as they are. */
export function askView(view: ViewName): void {
  useSession.setState({ viewAsk: { view } });
}
