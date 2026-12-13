// The manufacturing pipeline of spec §07, the steps Gate B has: evaluate the posed, fitted detail mesh, fix
// the scale from the posed body, write the file, re-import it, check it, label it. Pure: the worker calls it
// with a parsed mesh, a test calls it the same way in Node.
import type { ExportPhase, ExportReport } from '../../contracts/exportProtocol';
import type { ExportSnapshot } from '../../contracts/exportSnapshot';
import type { MeshData } from '../../contracts/meshData';
import { resolveDogState } from '../resolveDogState';
import { decideExportLabel } from './decideExportLabel';
import { readStl } from './readStl';
import { resolvePrintScale, scaleToPrintMm } from './scale';
import { measureBounds } from './triangleMesh';
import { validateGeometry } from './validateGeometry';
import { writeStl } from './writeStl';
import { writeThreeMf } from './writeThreeMf';

export interface ExportOutput {
  bytes: ArrayBuffer;
  extension: 'stl' | '3mf';
  mediaType: string;
  report: ExportReport;
}

/**
 * Input: the detail mesh and the snapshot (its `detailGlb` is not read here), and a callback told each phase
 * as it starts. Output: the file and its report. Throws RangeError if the size cannot be met (a ratio of 0, a
 * target on an axis the dog has no extent on).
 *
 * Trap: the label comes from the RE-IMPORTED file, never from the mesh that went in (spec §07 step 9): STL
 * rounds nothing here, but the check must be of what the person's slicer will open.
 * shortcut: a 3MF is written from the same welded millimetre mesh the STL check passed; there is no 3MF reader
 * to re-import it with. Add one before 3MF carries anything STL cannot (colour, several parts).
 * Not here yet, each a later step of §07: coat, collar and base (4, 5), the self-intersection RESOLVE (6,
 * DECISIONS O-SELF: a pose that folds the skin into itself is detected and Failed, not repaired), the union
 * (7), colour transfer (8), profile warnings. The print profile therefore changes nothing in the file yet.
 */
export function runExportPipeline(mesh: MeshData, snapshot: Omit<ExportSnapshot, 'detailGlb'>, onPhase: (phase: ExportPhase) => void = () => {}): ExportOutput {
  onPhase('shape');
  const morphWeights = mesh.morphs.map((morph) => snapshot.morphWeights[morph.name] ?? 0);
  const posedM = { positions: resolveDogState(mesh, morphWeights, snapshot.pose).positions, indices: mesh.indices };
  // D-SCALE-1: the scale is fixed from the posed body alone, before anything is generated at print size.
  const scale = resolvePrintScale(snapshot.export.size, measureBounds(posedM.positions));
  const meshMm = scaleToPrintMm(posedM, scale);

  onPhase('write');
  const stl = writeStl(meshMm);

  onPhase('check');
  const reimported = readStl(stl);
  const report = validateGeometry(reimported);
  const { label, failing, warnings } = decideExportLabel(report);
  const { min, max } = report.bounds;

  const asThreeMf = snapshot.export.format === '3mf';
  return {
    bytes: asThreeMf ? writeThreeMf(reimported).buffer : stl,
    extension: asThreeMf ? '3mf' : 'stl',
    mediaType: asThreeMf ? 'model/3mf' : 'model/stl',
    report: { label, failing, warnings, sizeMm: [max[0] - min[0], max[1] - min[1], max[2] - min[2]], triangleCount: report.triangleCount },
  };
}
