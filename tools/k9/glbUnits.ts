// Which unit a dog GLB is in, and the one rewrite that brings a millimetre GLB to the metres every package holds.
// Why: dogs.blend is modelled at true size with 1 Blender unit = 1 mm (scene unit scale 0.001, DECISIONS
// D-UNITS-1), and Blender's glTF exporter writes Blender units as they are. So a plain File > Export > glTF
// gives a Labrador 560 units tall. The pipeline takes that file AS IS and scales it here.
import type { Document } from '@gltf-transform/core';

/** A rest height (glTF Y, in the file's units) above this is millimetres: a dog is 0.1 to 1.5 m tall, 100 to 1,500 mm. */
export const MM_HEIGHT_OVER = 10;

/** Input: the rest bounds' Y extent. Output: metres per file unit, 0.001 for a millimetre file, else 1. */
export const metresPerUnit = (restHeight: number): number => (restHeight > MM_HEIGHT_OVER ? 0.001 : 1);

/**
 * Input: a glTF document and metres per unit. Side effect: every length in it is multiplied by `factor`:
 * positions and position morph targets, node translations, and the translation of each inverse bind matrix.
 * Trap: an accessor can be shared by two primitives or targets; each is scaled once (a Set), or it would shrink twice.
 * Normals, weights and the _REGION_* attributes are not lengths and are left alone.
 */
export function scaleDocumentLengths(doc: Document, factor: number): void {
  if (factor === 1) return;
  const root = doc.getRoot();
  const lengths = new Set(root.listMeshes().flatMap((mesh) => mesh.listPrimitives().flatMap((primitive) =>
    [primitive.getAttribute('POSITION'), ...primitive.listTargets().map((target) => target.getAttribute('POSITION'))])));
  for (const accessor of lengths) {
    if (!accessor) continue;
    accessor.setArray((accessor.getArray() as Float32Array).map((value) => value * factor));
  }
  for (const node of root.listNodes()) node.setTranslation(node.getTranslation().map((value) => value * factor) as [number, number, number]);
  const binds = new Set(root.listSkins().map((skin) => skin.getInverseBindMatrices()));
  for (const accessor of binds) {
    if (!accessor) continue;
    const matrices = (accessor.getArray() as Float32Array).slice();
    for (let start = 0; start < matrices.length; start += 16) for (const at of [12, 13, 14]) matrices[start + at] *= factor;   // column-major: the translation column
    accessor.setArray(matrices);
  }
}
