// Holds the Paint tool's own state (DECISIONS D-COLOUR-1): which tool, its colour, size and softness, symmetry,
// the recent colours, and the Undo and Redo steps. Never saved: the PAINT is in the project
// (projectStore `colour.paint`), this is only how the person is holding the brush.
// Undo keeps whole paint layers, not strokes: a layer is only its painted vertices (about 11 bytes each), a
// stroke commits a new one and never changes the old, so a step back is the layer that was there before.
import { create } from 'zustand';
import type { PaintLayer } from '../engine/colour/paintLayer';
import { PAINT_UNDO_STEPS } from '../engine/limits';
import { setPaint, useProject } from './projectStore';

export type PaintTool = 'brush' | 'eraser' | 'pick';

export interface PaintState {
  tool: PaintTool;
  /** Look: the pointer turns the view and paints nothing, for a phone where one finger is all there is. */
  look: boolean;
  /** The brush colour, sRGB hex. */
  colour: string;
  /** The brush radius on the dog itself, centimetres. */
  sizeCm: number;
  /** 0 a hard edge … 1 fading from the centre out. */
  softness: number;
  /** A dab is repeated on the other side of the dog. */
  symmetry: boolean;
  /** The last colours painted with, newest first. */
  recent: string[];
  undo: (PaintLayer | null)[];
  redo: (PaintLayer | null)[];
  /** The paint was made on another model of the breed and has been carried onto this one (D-REOPEN-2): the screen says so. */
  moved: boolean;
}

const RECENT_COLOURS = 6;

export const usePaint = create<PaintState>(() => ({ tool: 'brush', look: false, colour: '#f1ede4', sizeCm: 1.5, softness: 0.5, symmetry: true, recent: [], undo: [], redo: [], moved: false }));

// The layer this store last put in the project. Any other layer arriving there (Open, New, a restored
// autosave, paint carried to a new model) is not a step of this history: the steps are dropped, or Undo would
// bring back another dog's paint.
let ours: PaintLayer | null = null;
useProject.subscribe((project) => {
  if (project.colour.paint === ours) return;
  ours = project.colour.paint;
  usePaint.setState({ undo: [], redo: [] });
});

function put(paint: PaintLayer | null, undo: (PaintLayer | null)[], redo: (PaintLayer | null)[]): void {
  ours = paint;
  usePaint.setState({ undo, redo });
  setPaint(paint);
}

/** One finished stroke (or Clear, or colours taken from a photo): `next` becomes the paint and the one before it an Undo step. */
export function commitPaint(next: PaintLayer | null): void {
  const { undo } = usePaint.getState();
  put(next, [...undo, useProject.getState().colour.paint].slice(-PAINT_UNDO_STEPS), []);
}

export function undoPaint(): void {
  const { undo, redo } = usePaint.getState();
  if (undo.length) put(undo[undo.length - 1], undo.slice(0, -1), [...redo, useProject.getState().colour.paint]);
}

export function redoPaint(): void {
  const { undo, redo } = usePaint.getState();
  if (redo.length) put(redo[redo.length - 1], [...undo, useProject.getState().colour.paint], redo.slice(0, -1));
}

/** Sets the brush colour (the picker, a swatch, the eyedropper). It joins the recent colours once it has painted (notePainted). */
export function setBrush(change: Partial<Pick<PaintState, 'tool' | 'look' | 'colour' | 'sizeCm' | 'softness' | 'symmetry'>>): void {
  usePaint.setState(change);
}

/** The brush colour was painted with: it goes to the front of the recent colours. */
export function notePainted(): void {
  const { colour, recent } = usePaint.getState();
  usePaint.setState({ recent: [colour, ...recent.filter((hex) => hex !== colour)].slice(0, RECENT_COLOURS) });
}
