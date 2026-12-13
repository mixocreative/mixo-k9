// Holds the session state that is never saved: the current stage, the dialog over it, and the move log
// (spec §11 "State ownership"). Only goTo (src/stages/goTo.ts) writes the stage, the dialog and the log.
import type { ViewName } from '../engine/colour/photoProjection';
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
  /** The view whose photo of the owner's dog is laid over the dog, or null for none. The camera is held on that view meanwhile. */
  photoView: ViewName | null;
  /** What the next press on the photo does: take its colour for the brush, or take that spot as neutral (white balance). */
  photoTool: 'pick' | 'balance' | null;
  /** "Project colours" was pressed: the coat sync paints the dog from the photo on show. A new object each press. */
  projectAsk: object | null;
}

export const useSession = create<SessionState>(() => ({
  stage: 'boot',
  dialog: null,
  openGates: import.meta.env.DEV ? ['devBuild'] : [],
  moves: [],
  autosaveFailed: false,
  viewAsk: null,
  photoView: null,
  photoTool: null,
  projectAsk: null,
}));

export type { ViewName };

/** A view key was pressed. Not a stage move: the stage, and the person's work, stay as they are. */
export function askView(view: ViewName): void {
  useSession.setState({ viewAsk: { view } });
}

/** Shows the photo of a view over the dog (the camera goes to that view and is held there), or none. */
export function showPhoto(view: ViewName | null): void {
  useSession.setState({ photoView: view, photoTool: null });
}

/** Arms or disarms what the next press on the photo does. */
export function setPhotoTool(tool: SessionState['photoTool']): void {
  useSession.setState({ photoTool: tool });
}

/** "Project colours" was pressed. */
export function askProject(): void {
  useSession.setState({ projectAsk: {} });
}
