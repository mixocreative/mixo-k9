import { existsSync } from 'node:fs';
import { expect, test } from 'vitest';
import { canGo, entryOf, MOVES, STAGE_IDS, STEP_ORDER } from './registry';

const moved = (from: string, to: string, reason: string) => MOVES.some((m) => m.from === from && m.to === to && m.reason === reason);

test('the registry holds every id of spec §11', () => {
  expect([...STAGE_IDS].sort()).toEqual([
    'boot', 'breed', 'coat', 'collar', 'colour', 'colour.paint', 'dev.assetPreview', 'diagnostics',
    'export.result', 'export.running', 'export.setup', 'face', 'fit', 'pose', 'pose.drag', 'pose.rotate',
    'project.open', 'project.recover',
  ]);
});

test('every owner folder exists and has a README', () => {
  for (const id of STAGE_IDS) expect(existsSync(`${entryOf(id).owner}README.md`), id).toBe(true);
});

test('step stages reach each other in both directions', () => {
  for (const from of STEP_ORDER) for (const to of STEP_ORDER) expect(moved(from, to, 'user')).toBe(from !== to);
});

test('the export path: setup -> running -> result or back, result -> any step', () => {
  expect(moved('export.setup', 'export.running', 'user')).toBe(true);
  expect(moved('export.running', 'export.result', 'exportDone')).toBe(true);
  expect(moved('export.running', 'export.result', 'exportFailed')).toBe(true);
  expect(moved('export.running', 'export.setup', 'cancel')).toBe(true);
  expect(MOVES.filter((m) => m.from === 'export.running')).toHaveLength(3);
  for (const step of STEP_ORDER) expect(moved('export.result', step, 'user')).toBe(true);
});

test('a mode is entered only from its stage and left only to it', () => {
  for (const mode of STAGE_IDS.filter((id) => entryOf(id).kind === 'mode')) {
    const parent = entryOf(mode).parent;
    const ways = MOVES.filter((m) => (m.to === mode || m.from === mode) && entryOf(m.from).kind !== 'dialog' && entryOf(m.to).kind !== 'dialog');
    expect(ways).toEqual([{ from: parent, to: mode, reason: 'user' }, { from: mode, to: parent, reason: 'user' }]);
  }
});

test('dialogs open over stages and modes and close back; nothing returns to boot or opens over a job', () => {
  expect(moved('pose.rotate', 'diagnostics', 'user') && moved('diagnostics', 'pose.rotate', 'user')).toBe(true);
  expect(MOVES.some((m) => m.to === 'boot')).toBe(false);
  expect(MOVES.some((m) => m.from === 'export.running' && entryOf(m.to).kind === 'dialog')).toBe(false);
});

test('a gated stage cannot be entered while its gate is closed', () => {
  expect(canGo('breed', 'coat', 'user', [])).toBe(false);
  expect(canGo('breed', 'coat', 'user', ['proceduralCoat'])).toBe(true);
  expect(canGo('breed', 'pose.rotate', 'user', [])).toBe(false);
});
