// The move-log line as the walk expects it, written out a second time on purpose.
// Trap: do not import formatMove from src/stages/goTo.ts here. That file imports the session store, which reads
// import.meta.env and cannot load in Playwright's Node; and a test that formats with the app's own function
// would agree with any format at all.
import type { Move } from '../../src/stages/registry';

export const formatMove = (move: Move) => `[stage] ${move.from} -> ${move.to}  reason=${move.reason}  kept=none  discarded=none`;
