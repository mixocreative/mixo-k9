import { expect, test } from 'vitest';
import type { PaintLayer } from '../engine/colour/paintLayer';
import { PAINT_UNDO_STEPS } from '../engine/limits';
import { commitPaint, notePainted, redoPaint, setBrush, undoPaint, usePaint } from './paintStore';
import { setPaint, useProject } from './projectStore';

const layer = (vertex: number): PaintLayer => ({ topologyRevision: 'r', vertexCount: 9, indices: Uint32Array.of(vertex), rgba: Uint8Array.of(1, 2, 3, 255), points: new Float32Array(3) });
const paint = () => useProject.getState().colour.paint;

test('each stroke is one Undo step; Redo brings it back; a new stroke drops what could be redone', () => {
  const [a, b, c] = [layer(1), layer(2), layer(3)];
  commitPaint(a);
  commitPaint(b);
  undoPaint();
  expect(paint()).toBe(a);
  undoPaint();
  expect(paint()).toBeNull();
  undoPaint(); // nothing left: nothing happens
  expect(paint()).toBeNull();
  redoPaint();
  redoPaint();
  expect(paint()).toBe(b);
  undoPaint();
  commitPaint(c);
  redoPaint();
  expect(paint()).toBe(c);
  expect(usePaint.getState().undo).toEqual([null, a]);
});

test('Undo keeps a fixed number of steps', () => {
  for (let step = 0; step < PAINT_UNDO_STEPS + 5; step++) commitPaint(layer(step));
  expect(usePaint.getState().undo).toHaveLength(PAINT_UNDO_STEPS);
});

test('paint that arrives from elsewhere (an opened file, a restored autosave) is no step of this history', () => {
  commitPaint(layer(1));
  expect(usePaint.getState().undo.length).toBeGreaterThan(0);
  setPaint(layer(8)); // not through commitPaint: as Open does
  expect(usePaint.getState()).toMatchObject({ undo: [], redo: [] });
  undoPaint();
  expect(paint()!.indices[0]).toBe(8);
});

test('a colour joins the recent ones when it has painted, newest first, each once', () => {
  for (const colour of ['#111111', '#222222', '#111111']) {
    setBrush({ colour });
    notePainted();
  }
  expect(usePaint.getState().recent).toEqual(['#111111', '#222222']);
});
