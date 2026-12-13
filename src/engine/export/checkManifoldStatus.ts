// Asks Manifold whether it accepts a mesh as an oriented 2-manifold: a second opinion on validateGeometry's
// edge and winding counts, and the preflight the union needs (spec §07 step 7).
import Module, { type ErrorStatus, type ManifoldToplevel } from 'manifold-3d';
import type { TriangleMesh } from './triangleMesh';

let loading: Promise<ManifoldToplevel> | undefined;

/**
 * Input: a welded mesh. Output: 'NoError', or Manifold's reason ('NotManifold', 'NonFiniteVertex'...).
 * Side effect: loads the Manifold WASM once and keeps it.
 * Trap: this is not the label. Manifold says nothing about self-intersection, volume sign or part count, and
 * it is async; validateGeometry is the plain, synchronous measurement and decideExportLabel reads only that.
 * Trap: in Node the WASM is found beside the package. In the browser worker (Gate B) Vite must be told where
 * manifold.wasm is (`locateFile`); nothing in the app imports this file until then.
 */
export async function checkManifoldStatus(mesh: TriangleMesh): Promise<ErrorStatus> {
  loading ??= Module().then((wasm) => {
    wasm.setup();
    return wasm;
  });
  const wasm = await loading;
  try {
    const solid = new wasm.Manifold(new wasm.Mesh({ numProp: 3, vertProperties: mesh.positions, triVerts: mesh.indices }));
    const status = solid.status();
    solid.delete(); // WASM memory is not garbage-collected
    return status;
  } catch (error) {
    if (error instanceof wasm.ManifoldError) return error.code;
    throw error;
  }
}
