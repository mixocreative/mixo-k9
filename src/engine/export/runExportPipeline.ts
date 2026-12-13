// The manufacturing pipeline of spec §07, the steps Gate B has: evaluate the posed, fitted detail mesh, fix
// the scale from the posed body, write the file, re-import it, check it, rebuild it as one solid if it passes
// through itself, label it. No worker or DOM inside: the worker calls it with a parsed mesh, a test calls it
// the same way in Node.
import type { ExportPhase, ExportReport } from '../../contracts/exportProtocol';
import type { ExportSnapshot } from '../../contracts/exportSnapshot';
import type { MeshData } from '../../contracts/meshData';
import { SDF_MAX_VOXELS_DESKTOP } from '../limits';
import { resolveDogState } from '../resolveDogState';
import { decideExportLabel } from './decideExportLabel';
import { readStl } from './readStl';
import { resolveSelfIntersection } from './resolveSelfIntersection';
import { resolvePrintScale, scaleToPrintMm } from './scale';
import { measureBounds, type TriangleMesh } from './triangleMesh';
import { validateGeometry, type ValidationReport } from './validateGeometry';
import { writeStl } from './writeStl';
import { writeThreeMf } from './writeThreeMf';

export interface ExportOutput {
  bytes: ArrayBuffer;
  extension: 'stl' | '3mf';
  mediaType: string;
  report: ExportReport;
}

// Reads a written file back and measures it, so every check is of what the person's slicer will open (spec §07 step 9).
function readAndCheck(stl: ArrayBuffer): { stl: ArrayBuffer; reimported: TriangleMesh; report: ValidationReport } {
  const reimported = readStl(stl);
  return { stl, reimported, report: validateGeometry(reimported) };
}

/**
 * The "detect" of spec §07 "Posed self-intersection": true for a surface that is whole but overlaps itself,
 * as skin folded into skin, or as more closed pieces than intended.
 * Trap: only a whole surface. The rebuild counts crossings along columns, and a hole lets a column leak to
 * the edge of the grid; a mesh with holes or flipped faces stays Failed with its own reason.
 */
function needsRebuild(report: ValidationReport): boolean {
  const whole = report.nonFiniteCoords === 0 && report.boundaryEdges === 0 && report.overSharedEdges === 0 && report.misorientedEdges === 0;
  return whole && (report.selfIntersections > 0 || report.partCount > report.intendedParts);
}

/**
 * Input: the detail mesh and the snapshot (its `detailGlb` is not read here), a callback told each phase as
 * it starts, and the most grid nodes a rebuild may spend on this device (limits.ts). Output: the file and its
 * report. Throws RangeError if the size cannot be met (a ratio of 0, a target on an axis the dog has no extent
 * on). Side effect: the first rebuild loads the Manifold WASM; a standing dog never does.
 *
 * Trap: the label comes from the RE-IMPORTED file, never from the mesh that went in (spec §07 step 9): STL
 * rounds nothing here, but the check must be of what the person's slicer will open. A rebuilt dog is written
 * and checked again; the rebuild is never trusted to be a solid (D-LABEL-1).
 * Trap: a dog that does not pass through itself is exported as it is, vertex for vertex. Only a folded one
 * is rebuilt, and that one loses detail finer than `rebuiltVoxelMm`.
 * shortcut: the scale is not fixed again after a rebuild. The grid rounds off a thin top (an ear tip), so the
 * height can come out under the target by part of a voxel, past boundsTolMm. Rescale when a print shows it matters.
 * shortcut: a 3MF is written from the same welded millimetre mesh the STL check passed; there is no 3MF reader
 * to re-import it with. Add one before 3MF carries anything STL cannot (colour, several parts).
 * Not here yet, each a later step of §07: coat, collar and base (4, 5), the union (7), colour transfer (8),
 * profile warnings, the memory estimate before the rebuild. The print profile therefore changes nothing in
 * the file yet, and a rebuilt full-colour dog would be shape only (its vertices are new).
 */
export async function runExportPipeline(
  mesh: MeshData,
  snapshot: Omit<ExportSnapshot, 'detailGlb'>,
  onPhase: (phase: ExportPhase) => void = () => {},
  maxVoxels = SDF_MAX_VOXELS_DESKTOP,
): Promise<ExportOutput> {
  onPhase('shape');
  const morphWeights = mesh.morphs.map((morph) => snapshot.morphWeights[morph.name] ?? 0);
  const posedM = { positions: resolveDogState(mesh, morphWeights, snapshot.pose).positions, indices: mesh.indices };
  // D-SCALE-1: the scale is fixed from the posed body alone, before anything is generated at print size.
  const scale = resolvePrintScale(snapshot.export.size, measureBounds(posedM.positions));
  const meshMm = scaleToPrintMm(posedM, scale);

  onPhase('write');
  const stl = writeStl(meshMm);
  onPhase('check');
  let checked = readAndCheck(stl);
  let rebuiltVoxelMm: number | null = null;
  if (needsRebuild(checked.report)) {
    onPhase('rebuild');
    const rebuilt = await resolveSelfIntersection(checked.reimported, maxVoxels);
    rebuiltVoxelMm = rebuilt.voxelMm;
    checked = readAndCheck(writeStl(rebuilt.meshMm));
  }
  const { reimported, report } = checked;
  const { label, failing, warnings } = decideExportLabel(report);
  const { min, max } = report.bounds;

  const asThreeMf = snapshot.export.format === '3mf';
  return {
    bytes: asThreeMf ? writeThreeMf(reimported).buffer : checked.stl,
    extension: asThreeMf ? '3mf' : 'stl',
    mediaType: asThreeMf ? 'model/3mf' : 'model/stl',
    report: { label, failing, warnings, sizeMm: [max[0] - min[0], max[1] - min[1], max[2] - min[2]], triangleCount: report.triangleCount, rebuiltVoxelMm },
  };
}
