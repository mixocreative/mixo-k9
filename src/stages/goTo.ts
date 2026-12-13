// Moves the app to another stage: the ONE way a stage changes (spec §11). A grep for `goTo(` lists every path.
import { MOVE_LOG_MAX, useSession, type MoveLine } from '../state/sessionStore';
import { canGo, entryOf, type MoveReason, type StageId } from './registry';

/** What a move does to the person's work, in words for the log. */
export interface WorkNote { kept: string; discarded: string }

// Gate 0 has no project state, so every move keeps and discards nothing. From Gate B on, a caller whose move
// can drop work (New, Open, a breed switch) must pass a real note: that is what the log line is for.
const NO_PROJECT_YET: WorkNote = { kept: 'none', discarded: 'none' };

/** The trace line, readable without tools: `[stage] fit -> pose  reason=user  kept=none  discarded=none`. */
export function formatMove(line: MoveLine): string {
  return `[stage] ${line.from} -> ${line.to}  reason=${line.reason}  kept=${line.kept}  discarded=${line.discarded}`;
}

/**
 * Moves to `to`. Inputs: target id, reason, what happens to the work.
 * Side effects: sets the session's stage or dialog, appends one line to the move log and prints it.
 * Throws on a move the registry does not allow: the UI only offers allowed moves, so that is a bug, not input.
 * Trap: a dialog closes back to the stage it opened over, never to another one; the table alone cannot say that.
 */
export function goTo(to: StageId, reason: MoveReason, work: WorkNote = NO_PROJECT_YET): void {
  const session = useSession.getState();
  const from = session.dialog ?? session.stage;
  const closesElsewhere = session.dialog !== null && to !== session.stage;
  if (closesElsewhere || !canGo(from, to, reason, session.openGates)) {
    throw new Error(`[stage] refused ${from} -> ${to}  reason=${reason}`);
  }
  const line: MoveLine = { from, to, reason, ...work };
  console.info(formatMove(line));
  const opensDialog = entryOf(to).kind === 'dialog';
  useSession.setState({
    stage: opensDialog ? session.stage : to,
    dialog: opensDialog ? to : null,
    moves: [...session.moves, line].slice(-MOVE_LOG_MAX),
  });
}
