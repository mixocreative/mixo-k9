// The manufacturing pipeline of spec §07, the steps Gate B has: evaluate the posed, fitted detail mesh, fix
// the scale from the posed body, write the file, re-import it, check it, rebuild it as one solid if it passes
// through itself, label it. No worker or DOM inside: the worker calls it with a parsed mesh, a test calls it
// the same way in Node.
import type { ExportPhase, ExportReport } from '../../contracts/exportProtocol';
import type { ExportSnapshot } from '../../contracts/exportSnapshot';
import type { MeshData } from '../../contracts/meshData';
import { composeCoat } from '../colour/composeCoat';
import { RESOLVE_ATTEMPTS, RESOLVE_CLEAR_VOXELS, RESOLVE_RETRY_BUDGET, SDF_MAX_VOXELS_DESKTOP } from '../limits';
import { poseParts, prepareParts, type ChosenPart } from '../parts/joinParts';
import { checkPoseStands } from '../pose/checkPoseStands';
import { resolveDogState } from '../resolveDogState';
import { decideExportLabel } from './decideExportLabel';
import { readStl } from './readStl';
import { resolveSelfIntersection } from './resolveSelfIntersection';
import { resolvePrintScale, scaleToPrintMm } from './scale';
import { transferColours } from './transferColour';
import { joinMeshes, measureBounds, type TriangleMesh } from './triangleMesh';
import { validateGeometry, type ValidationReport } from './validateGeometry';
import { writeGlb } from './writeGlb';
import { writeStl } from './writeStl';
import { writeThreeMf } from './writeThreeMf';

export interface ExportOutput {
  bytes: ArrayBuffer;
  extension: 'stl' | '3mf' | 'glb';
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
 * Input: the detail mesh and the snapshot (its `detailGlb` and part bytes are not read here), a callback told
 * each phase as it starts, the most grid nodes a rebuild may spend on this device (limits.ts), and the chosen
 * ear and tail parts as parsed meshes. Output: the file and its report. Throws RangeError if the size cannot be met (a ratio of 0, a target on an axis the dog has no extent
 * on). Side effect: the first rebuild loads the Manifold WASM; a standing dog never does.
 *
 * Trap: the label comes from the RE-IMPORTED file, never from the mesh that went in (spec §07 step 9): STL
 * rounds nothing here, but the check must be of what the person's slicer will open. A rebuilt dog is written
 * and checked again; the rebuild is never trusted to be a solid (D-LABEL-1), and one that fails is rebuilt
 * on a coarser grid, RESOLVE_ATTEMPTS times in all, before the file is Failed.
 * Trap: a dog that does not pass through itself is exported as it is, vertex for vertex. Only a folded one
 * is rebuilt, and that one loses detail finer than `rebuiltVoxelMm`.
 * shortcut: the scale is not fixed again after a rebuild. The grid rounds off a thin top (an ear tip), so the
 * height can come out under the target by part of a voxel, past boundsTolMm. Rescale when a print shows it matters.
 * shortcut: a 3MF is written from the same welded millimetre mesh the STL check passed; there is no 3MF reader
 * to re-import it with. Add one before 3MF carries anything STL cannot (colour, several parts).
 * Trap: a dog with a swapped ear or tail is ALWAYS rebuilt, and no rule here says so. The body with its own
 * ear cut off and capped, and the part pushed into it, are closed surfaces that cross or sit apart, which is
 * exactly what needsRebuild looks for; the rebuild's union is what makes them one solid (D-PARTS-2). Not a part
 * seated on a socket base (D-PARTS-3): its ring copies the body's, so the STL weld alone closes it.
 * Trap: the scale is still fixed from the body alone, own ears and tail included (D-SCALE-1), so the same dog
 * is the same size whichever parts it wears; an erect ear then stands above the target height.
 * Colour (step 8): with the Full colour profile, a 3MF or GLB carries the coat (base, pattern, paint), composed
 * on the detail mesh by the function the viewport shows (composeCoat) and carried onto the vertices that are
 * written by nearest surface point (transferColour.ts), rebuilt or not. STL is always shape only.
 * Not here yet, each a later step of §07: coat geometry, collar and base (4, 5), the union (7), profile
 * warnings, the memory estimate before the rebuild. Resin and FDM therefore differ in nothing in the file yet.
 */
export async function runExportPipeline(
  mesh: MeshData,
  snapshot: Omit<ExportSnapshot, 'detailGlb' | 'parts'>,
  onPhase: (phase: ExportPhase) => void = () => {},
  maxVoxels = SDF_MAX_VOXELS_DESKTOP,
  parts: readonly ChosenPart[] = [],
): Promise<ExportOutput> {
  onPhase('shape');
  const morphWeights = mesh.morphs.map((morph) => snapshot.morphWeights[morph.name] ?? 0);
  const state = resolveDogState(mesh, morphWeights, snapshot.pose);
  let posedM: TriangleMesh = { positions: state.positions, indices: mesh.indices };
  if (parts.length > 0) {
    const prepared = prepareParts(mesh, parts);
    posedM = joinMeshes({ positions: state.positions, indices: prepared.cut.indices }, poseParts(prepared, state));
  }
  // D-SCALE-1: the scale is fixed from the posed body alone, before anything is generated at print size.
  const scale = resolvePrintScale(snapshot.export.size, measureBounds(state.positions));
  const meshMm = scaleToPrintMm(posedM, scale);

  onPhase('write');
  const stl = writeStl(meshMm);
  onPhase('check');
  let checked = readAndCheck(stl);
  let rebuiltVoxelMm: number | null = null;
  if (needsRebuild(checked.report)) {
    onPhase('rebuild');
    const folded = checked.reimported;
    // The grid can leave two sheets of the surface a hair apart (a thigh against the belly), and the rebuild's
    // nudge then pushes one through the other: one or two crossing pairs, by the luck of where the grid's
    // nodes fall. So a rebuild that fails its check is tried again: on a grid a little coarser, which falls
    // elsewhere, and with the field cleared, which leaves the nudge next to nothing to do (and costs twice the
    // triangles, the reason the first try goes without).
    for (let attempt = 0, budget = maxVoxels; attempt < RESOLVE_ATTEMPTS; attempt++, budget *= RESOLVE_RETRY_BUDGET) {
      const rebuilt = await resolveSelfIntersection(folded, budget, attempt === 0 ? 0 : RESOLVE_CLEAR_VOXELS);
      rebuiltVoxelMm = rebuilt.voxelMm;
      checked = readAndCheck(writeStl(rebuilt.meshMm));
      if (decideExportLabel(checked.report).label === 'printable') break;
    }
  }
  const { reimported, report } = checked;
  const decided = decideExportLabel(report);
  const { label, failing } = decided;
  // A dog posed by hand that no longer stands on its own: a warning beside the label, never the label (D-LABEL-1).
  const warnings = checkPoseStands(mesh, morphWeights, snapshot.pose) === false ? [...decided.warnings, 'WARN-TIPS'] : decided.warnings;
  const { min, max } = report.bounds;

  const { format } = snapshot.export;
  const coloured = snapshot.export.printProfile === 'fullColour' && format !== 'stl';
  let rgb: Float32Array | null = null;
  if (coloured) {
    onPhase('colour');
    // From the WHOLE body as posed, its own ears and tail included, before any rebuild: those are the vertices
    // the coat was composed on. A swapped ear or tail has no coat of its own yet, so it takes the colour of the
    // body nearest it, which at its root is the skin it grows from and further out is the ear or tail it replaced.
    const bodyMm = scaleToPrintMm({ positions: state.positions, indices: mesh.indices }, scale);
    rgb = transferColours(bodyMm, composeCoat(mesh, snapshot.colour, snapshot.breed.topologyRevision), reimported.positions);
  }
  const bytes = format === '3mf' ? writeThreeMf(reimported, rgb).buffer : format === 'glb' ? ((await writeGlb(reimported, rgb)).buffer as ArrayBuffer) : checked.stl;
  return {
    bytes,
    extension: format,
    mediaType: { stl: 'model/stl', '3mf': 'model/3mf', glb: 'model/gltf-binary' }[format],
    report: { label, failing, warnings, sizeMm: [max[0] - min[0], max[1] - min[1], max[2] - min[2]], triangleCount: report.triangleCount, rebuiltVoxelMm, coloured },
  };
}
