import { beforeEach, expect, test, vi } from 'vitest';
import { MOVE_LOG_MAX, useSession } from '../state/sessionStore';
import { formatMove, goTo } from './goTo';

beforeEach(() => {
  useSession.setState({ stage: 'breed', dialog: null, openGates: [], moves: [] });
  vi.spyOn(console, 'info').mockImplementation(() => {});
});

test('a move sets the stage and writes one log line', () => {
  goTo('fit', 'user');
  const { stage, moves } = useSession.getState();
  expect(stage).toBe('fit');
  expect(moves).toEqual([{ from: 'breed', to: 'fit', reason: 'user', kept: 'none', discarded: 'none' }]);
  expect(console.info).toHaveBeenCalledWith('[stage] breed -> fit  reason=user  kept=none  discarded=none');
  expect(formatMove(moves[0])).toBe('[stage] breed -> fit  reason=user  kept=none  discarded=none');
});

test('a move the registry does not allow throws and changes nothing', () => {
  expect(() => goTo('export.result', 'user')).toThrow('refused breed -> export.result');
  expect(() => goTo('fit', 'cancel')).toThrow('refused');
  expect(useSession.getState()).toMatchObject({ stage: 'breed', moves: [] });
});

test('a dialog opens over the stage and closes back to it, never elsewhere', () => {
  goTo('diagnostics', 'user');
  expect(useSession.getState()).toMatchObject({ stage: 'breed', dialog: 'diagnostics' });
  expect(() => goTo('fit', 'user')).toThrow('refused diagnostics -> fit');
  goTo('breed', 'user');
  expect(useSession.getState()).toMatchObject({ stage: 'breed', dialog: null });
});

test('the log keeps only the last moves', () => {
  for (let i = 0; i < MOVE_LOG_MAX; i += 1) { goTo('fit', 'user'); goTo('breed', 'user'); }
  expect(useSession.getState().moves).toHaveLength(MOVE_LOG_MAX);
});
