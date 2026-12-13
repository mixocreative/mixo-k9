// Decides Printable or Failed from a validation report. The only place a label is assigned (R12, D-LABEL-1).
import type { ValidationReport } from './validateGeometry';

/** One code per solid check of spec §07 step 9, in the order the spec lists them. */
export type SolidCheckCode =
  | 'SOLID-NONFINITE'
  | 'SOLID-DEGENERATE'
  | 'SOLID-OPEN'
  | 'SOLID-EDGE'
  | 'SOLID-WINDING'
  | 'SOLID-SELFINT'
  | 'SOLID-VOLUME'
  | 'SOLID-PARTS';

export interface ExportLabel {
  label: 'printable' | 'failed';
  /** The solid checks that did not pass; empty when Printable. */
  failing: SolidCheckCode[];
  /** Profile warnings, shown beside either label. */
  warnings: string[];
}

/**
 * Input: the report of the re-imported file. Output: the label, the failing checks, the warnings. Pure.
 * Trap: warnings and bounds never reach `failing`. A thin ear or a size off by a millimetre is shown beside
 * the label; only the solid checks decide it (D-LABEL-1).
 */
export function decideExportLabel(report: ValidationReport): ExportLabel {
  const passed: Record<SolidCheckCode, boolean> = {
    'SOLID-NONFINITE': report.nonFiniteCoords === 0,
    'SOLID-DEGENERATE': report.degenerateTriangles === 0,
    'SOLID-OPEN': report.boundaryEdges === 0,
    'SOLID-EDGE': report.overSharedEdges === 0,
    'SOLID-WINDING': report.misorientedEdges === 0,
    'SOLID-SELFINT': report.selfIntersections === 0,
    // Written as `> 0` and not `<= 0` negated the other way round: a NaN volume must fail.
    'SOLID-VOLUME': report.signedVolume > 0,
    'SOLID-PARTS': report.partCount === report.intendedParts,
  };
  const failing = (Object.keys(passed) as SolidCheckCode[]).filter((code) => !passed[code]);
  return { label: failing.length === 0 ? 'printable' : 'failed', failing, warnings: report.warnings };
}
