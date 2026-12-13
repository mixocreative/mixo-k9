// The messages between the page and the export worker (spec §08A "Export worker protocol").
// Every message carries the protocol version and a job id; the page ignores messages from a job it has dropped.
// Cancel is not a message: the page terminates the worker (D-CANCEL-1).
import type { SolidCheckCode } from '../engine/export/decideExportLabel';
import type { ExportSnapshot } from './exportSnapshot';

/** Bump when a message changes shape. Page and worker ship in one build, so a mismatch is a stale cached chunk. */
export const EXPORT_PROTOCOL_VERSION = 3;

/** The steps the person sees named while they wait, in order. `rebuild` happens only for a dog that folds into itself, `colour` only for a full-colour file. */
export type ExportPhase = 'read' | 'shape' | 'write' | 'check' | 'rebuild' | 'colour';

export interface ExportFile { path: string; mediaType: string; sha256: string; bytes: ArrayBuffer }

/** What the result screen shows. `label` is decideExportLabel's and nobody else's (D-LABEL-1). */
export interface ExportReport {
  label: 'printable' | 'failed';
  failing: SolidCheckCode[];
  warnings: string[];
  /** Width (X), height (Y), length (Z) of the exported body, millimetres. */
  sizeMm: [number, number, number];
  triangleCount: number;
  /**
   * null when the file is the posed mesh itself. Otherwise the dog passed through itself and was rebuilt as
   * one solid on a grid of this spacing (spec §07 "Posed self-intersection"): detail finer than this is gone.
   */
  rebuiltVoxelMm: number | null;
  /** The file carries the coat's colours (Full colour, as 3MF or GLB). False for a shape-only file. */
  coloured: boolean;
}

interface Envelope { protocolVersion: number; jobId: number }

export type ToExportWorker = Envelope & { type: 'start'; snapshot: ExportSnapshot };

export type ExportWorkerEvent =
  | { type: 'progress'; phase: ExportPhase; fraction: number }
  /** A file was written and checked. `report.label` may still be Failed: the file is then not a solid. */
  | { type: 'done'; files: ExportFile[]; report: ExportReport }
  /** No file: the job itself broke. `code` is stable (EXPORT-SIZE: the size cannot be met; EXPORT-ERROR: a bug). */
  | { type: 'failed'; code: 'EXPORT-SIZE' | 'EXPORT-ERROR'; detail: string };

export type FromExportWorker = Envelope & ExportWorkerEvent;
