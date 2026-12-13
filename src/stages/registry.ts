// Declares every stage, mode, dialog and job state once, and every move allowed between them (spec §11).
// Add a stage HERE first: code, tests, logs and docs use its id, never a copy of its title.
// Ids use screen words (D-IDS-1) and are never renamed or reused.
// Trap: this file is pure data. No React, no CSS, no import.meta: the stage walk imports it from Node.
import type { StringKey } from '../ui/locale';

export type StageKind = 'stage' | 'mode' | 'dialog' | 'job';
/** What must be true for a gated stage to exist: the breed has a procedural coat; this is a development build. */
export type Gate = 'proceduralCoat' | 'devBuild';
/** Why a move happened. A closed list (spec §11). */
export type MoveReason = 'user' | 'restore' | 'exportDone' | 'exportFailed' | 'cancel' | 'capability';

export interface StageEntry {
  kind: StageKind;
  /** Key of the title in src/ui/locale.ts; a stage without a string does not compile. */
  titleKey: StringKey;
  /** The folder that owns the stage's code. All share src/stages/ until a stage has a file of its own. */
  owner: string;
  /** The stage exists only while this gate is open. */
  gate?: Gate;
  /** A mode's stage: the mode is entered from it and Done returns to it. */
  parent?: string;
}

const OWNER = 'src/stages/';

export const STAGES = {
  'boot': { kind: 'stage', titleKey: 'title.boot', owner: OWNER },
  'breed': { kind: 'stage', titleKey: 'title.breed', owner: OWNER },
  'fit': { kind: 'stage', titleKey: 'title.fit', owner: OWNER },
  'coat': { kind: 'stage', titleKey: 'title.coat', owner: OWNER, gate: 'proceduralCoat' },
  'colour': { kind: 'stage', titleKey: 'title.colour', owner: `${OWNER}colour/` },
  'colour.paint': { kind: 'mode', titleKey: 'title.colour.paint', owner: `${OWNER}colour/`, parent: 'colour' },
  'collar': { kind: 'stage', titleKey: 'title.collar', owner: OWNER },
  'pose': { kind: 'stage', titleKey: 'title.pose', owner: `${OWNER}pose/` },
  'pose.rotate': { kind: 'mode', titleKey: 'title.pose.rotate', owner: `${OWNER}pose/`, parent: 'pose' },
  'pose.drag': { kind: 'mode', titleKey: 'title.pose.drag', owner: `${OWNER}pose/`, parent: 'pose' },
  'face': { kind: 'stage', titleKey: 'title.face', owner: OWNER },
  'export.setup': { kind: 'stage', titleKey: 'title.export.setup', owner: OWNER },
  'export.running': { kind: 'job', titleKey: 'title.export.running', owner: OWNER },
  'export.result': { kind: 'stage', titleKey: 'title.export.result', owner: OWNER },
  'project.open': { kind: 'dialog', titleKey: 'title.project.open', owner: OWNER },
  'project.recover': { kind: 'dialog', titleKey: 'title.project.recover', owner: OWNER },
  'diagnostics': { kind: 'dialog', titleKey: 'title.diagnostics', owner: OWNER },
  'dev.assetPreview': { kind: 'stage', titleKey: 'title.dev.assetPreview', owner: OWNER, gate: 'devBuild' },
} as const satisfies Record<string, StageEntry>;

export type StageId = keyof typeof STAGES;
export const STAGE_IDS = Object.keys(STAGES) as StageId[];

/** One entry, with the optional fields readable whatever the id. */
export const entryOf = (id: StageId): StageEntry & { parent?: StageId } => STAGES[id];

/** The guided flow, in order (spec §04A): the stages that reach each other in both directions. */
export const STEP_ORDER: readonly StageId[] = ['breed', 'fit', 'coat', 'colour', 'collar', 'pose', 'face', 'export.setup'];

export interface Move { from: StageId; to: StageId; reason: MoveReason }

/**
 * Builds the table of allowed moves from the rules of spec §11 "Transitions". Output: every (from, to, reason).
 * Trap: `restore` moves from boot to a restored stage, and `capability` moves off a stage a breed lacks, are not
 * in the table yet: nothing can restore or switch breed before Gate B. Add them with the feature that makes them.
 */
function buildMoves(): Move[] {
  const moves: Move[] = [];
  const add = (from: StageId, to: StageId, reason: MoveReason) => moves.push({ from, to, reason });
  const ofKind = (...kinds: StageKind[]) => STAGE_IDS.filter((id) => kinds.includes(STAGES[id].kind));

  // First run. The closed reason list has no "first run"; `restore` with nothing to restore is the nearest.
  add('boot', 'breed', 'restore');
  for (const from of STEP_ORDER) for (const to of STEP_ORDER) if (from !== to) add(from, to, 'user');
  for (const mode of ofKind('mode')) {
    const parent = entryOf(mode).parent!;
    add(parent, mode, 'user');
    add(mode, parent, 'user'); // Done
    // The modes of one stage are tools on the same work (Rotate joints, Drag paws): each reaches the other
    // directly, without going out through Done and back in.
    for (const other of ofKind('mode')) if (other !== mode && entryOf(other).parent === parent) add(mode, other, 'user');
  }
  add('export.setup', 'export.running', 'user'); // Export
  add('export.running', 'export.result', 'exportDone');
  add('export.running', 'export.result', 'exportFailed');
  add('export.running', 'export.setup', 'cancel');
  for (const step of STEP_ORDER) add('export.result', step, 'user'); // Edit, or Export again
  for (const step of STEP_ORDER) {
    add(step, 'dev.assetPreview', 'user');
    add('dev.assetPreview', step, 'user');
  }
  // A dialog opens over any stage or mode and closes back to it (goTo checks that "back" is the same one).
  // Not over boot (it moves on by itself) and not over a running job.
  for (const dialog of ofKind('dialog')) {
    for (const under of ofKind('stage', 'mode')) {
      if (under === 'boot') continue;
      add(under, dialog, 'user');
      add(dialog, under, 'user');
    }
  }
  return moves;
}

export const MOVES: readonly Move[] = buildMoves();

/** True if the stage exists with these gates open. */
export function isOpen(id: StageId, openGates: readonly Gate[]): boolean {
  const gate = entryOf(id).gate;
  return !gate || openGates.includes(gate);
}

/** True if the move is in the table and its target exists. */
export function canGo(from: StageId, to: StageId, reason: MoveReason, openGates: readonly Gate[]): boolean {
  return isOpen(to, openGates) && MOVES.some((move) => move.from === from && move.to === to && move.reason === reason);
}
