import { expect, test } from 'vitest';
import { decidePrimary, exitHandle, keysForMove } from './handles';
import { canGo, entryOf, MOVES, STAGE_IDS } from './registry';

const ALL_GATES = ['proceduralCoat', 'devBuild'] as const;

test('every stage and mode but boot has one primary, and it is an allowed move', () => {
  for (const id of STAGE_IDS) {
    const primary = decidePrimary(id);
    const kind = entryOf(id).kind;
    expect(primary !== null, id).toBe((kind === 'stage' || kind === 'mode') && id !== 'boot');
    if (primary) expect(canGo(id, primary.to, primary.reason, ALL_GATES), id).toBe(true);
  }
});

test('every move a person makes has a key; boot and the export job move by themselves', () => {
  const bySelf = (reason: string) => reason === 'exportDone' || reason === 'exportFailed';
  for (const move of MOVES) expect(keysForMove(move).length > 0, exitHandle(move)).toBe(move.from !== 'boot' && !bySelf(move.reason));
});

test('from one stage, no key performs two moves (a dialog\'s Close aside: it returns to whatever is under it)', () => {
  const seen = new Set<string>();
  for (const move of MOVES) {
    if (entryOf(move.from).kind === 'dialog') continue;
    for (const key of keysForMove(move)) {
      const onScreen = `${key} while in ${move.from}`;
      expect(seen.has(onScreen), onScreen).toBe(false);
      seen.add(onScreen);
    }
  }
});
