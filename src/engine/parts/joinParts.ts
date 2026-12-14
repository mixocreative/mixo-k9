// Puts the chosen ear and tail parts on a dog: what is worked out once per breed mesh and choice, and what is
// worked out for each pose. The preview and the export both call this, each on its own mesh (R17). Pure.
import type { MeshData } from '../../contracts/meshData';
import { joinMeshes, type TriangleMesh } from '../export/triangleMesh';
import type { DogState } from '../resolveDogState';
import { cutOwnSkin, type OwnSkinCut } from './cutOwnSkin';
import { fitPart, posePart, type FittedPart, type PartSide } from './fitPart';
import { seatRing } from './socketRing';

/** One chosen catalogue part: its solid as read from its GLB, and the item's `sides`. */
export interface ChosenPart { mesh: MeshData; sides: readonly string[] }

export interface PreparedParts { fitted: FittedPart[]; cut: OwnSkinCut }

/**
 * Input: the breed mesh and the chosen parts. Output: each part fitted to each of its sides, and the body's
 * triangles with the skin those parts replace taken off. A side the breed has no bones for is left out, and
 * its own skin stays. A hole a part seats on (D-PARTS-3) is dropped from `cut.loops`: that part closes it, not a cap.
 */
export function prepareParts(body: MeshData, parts: readonly ChosenPart[]): PreparedParts {
  const fitted = parts.flatMap((part) => part.sides.flatMap((side) => fitPart(part.mesh, body, side as PartSide) ?? []));
  const own = new Uint8Array(body.positions.length / 3);
  for (const part of fitted) part.own.forEach((flag, vertex) => { own[vertex] |= flag; });
  const cut = cutOwnSkin(body.indices, own);
  const seated = new Set(fitted.flatMap((part) => part.seat?.map(([vertex]) => vertex) ?? []));
  return { fitted, cut: { ...cut, loops: cut.loops.filter((loop) => !loop.every((vertex) => seated.has(vertex))) } };
}

/**
 * Input: the prepared parts and the dog's resolved state on the same mesh. Output: what is added to the cut
 * body, as one triangle list in metres: every part posed, and a cap over each hole.
 * Why the caps: taking the breed's own ear off opens the head, and the export's rebuild reads only closed
 * surfaces. A cap is a fan from the middle of the hole's rim; it carries copies of the rim's posed positions,
 * exactly, so a reader that welds by position (an STL) closes the body with it.
 * A seated part's root ring takes the body's posed ring positions exactly (seatRing), which welds it the same way.
 * Trap: the result is not one solid. The parts pass through the body and the caps: the export's rebuild
 * (resolveSelfIntersection) is what makes one solid of them, and the preview just draws them overlapping.
 */
export function poseParts(prepared: PreparedParts, state: DogState): TriangleMesh {
  const pieces: TriangleMesh[] = prepared.fitted.map((part) => {
    const positions = posePart(part, state.skinMatrices, state.morphWeights, state.liftM);
    if (part.seat) seatRing(positions, part.seat, state.positions);
    return { positions, indices: part.mesh.indices };
  });
  for (const loop of prepared.cut.loops) {
    const positions = new Float32Array((loop.length + 1) * 3);
    const indices = new Uint32Array(loop.length * 3);
    loop.forEach((vertex, i) => {
      for (let axis = 0; axis < 3; axis++) {
        positions[i * 3 + axis] = state.positions[vertex * 3 + axis];
        positions[loop.length * 3 + axis] += state.positions[vertex * 3 + axis] / loop.length;
      }
      indices.set([loop.length, (i + 1) % loop.length, i], i * 3);
    });
    pieces.push({ positions, indices });
  }
  return joinMeshes(...pieces);
}
