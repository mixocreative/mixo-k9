// Names the data-ui handle of every key that moves between stages, and picks the one primary action of a view.
// The shell draws the keys with these names and the stage walk presses them, so a handle is spelled once.
// Pure: no React. Handles are `<stageId>.<part>`, unique and never reused (spec §11).
import type { StringKey } from '../ui/locale';
import { entryOf, STEP_ORDER, type Move, type MoveReason, type StageId } from './registry';

/** The stage's own root. `.root` keeps it apart from a mode's id: `pose.rotate` is a mode, `pose.rotate.root` its root. */
export const rootHandle = (id: StageId) => `${id}.root`;
export const primaryHandle = (id: StageId) => `${id}.primary`;
/** A key of the step list, which belongs to the shell and not to one stage. */
export const stepHandle = (to: StageId) => `shell.steps.${to}`;
export const closeHandle = (dialog: StageId) => `${dialog}.close`;
/** Any other way out. The reason is in the name only when one target has several (export finishes or fails). */
export const exitHandle = (move: Move) => `${move.from}.go.${move.to}${move.reason === 'user' ? '' : `.${move.reason}`}`;

export interface PrimaryAction { to: StageId; reason: MoveReason; labelKey: StringKey }

/**
 * The one main action of a view (spec §04A "One primary key per view"), or null where a view has none.
 * Export holds it outside modes; Done holds it in a mode. Dialogs, the running job and boot hold none.
 */
export function decidePrimary(id: StageId): PrimaryAction | null {
  const entry = entryOf(id);
  if (entry.kind === 'mode') return { to: entry.parent!, reason: 'user', labelKey: 'key.done' };
  if (entry.kind !== 'stage' || id === 'boot') return null;
  if (id === 'export.setup') return { to: 'export.running', reason: 'user', labelKey: 'key.export' };
  if (id === 'export.result') return { to: 'export.setup', reason: 'user', labelKey: 'key.exportAgain' };
  return { to: 'export.setup', reason: 'user', labelKey: 'key.export' };
}

/**
 * The handles of the keys that perform a move: [] for boot (it moves on by itself) and for the two moves the
 * export job makes when it ends, the dialog's Close, the step list and/or the primary, and otherwise the move's
 * own exit key. A move can have two keys (a step key and the primary both lead to Export); every move a person
 * makes has at least one.
 */
export function keysForMove(move: Move): string[] {
  const from = entryOf(move.from);
  if (move.from === 'boot') return [];
  // The export job makes these two itself when the worker ends (src/state/exportJob.ts); no key does.
  if (move.reason === 'exportDone' || move.reason === 'exportFailed') return [];
  if (from.kind === 'dialog') return [closeHandle(move.from)];
  const keys: string[] = [];
  if (from.kind === 'stage' && move.reason === 'user' && STEP_ORDER.includes(move.to)) keys.push(stepHandle(move.to));
  const primary = decidePrimary(move.from);
  if (primary && primary.to === move.to && primary.reason === move.reason) keys.push(primaryHandle(move.from));
  return keys.length ? keys : [exitHandle(move)];
}
