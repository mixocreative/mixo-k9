// Asks Manifold whether it accepts a mesh as an oriented 2-manifold: a second opinion on validateGeometry's
// edge and winding counts, and the preflight the union needs (spec §07 step 7).
import type { ErrorStatus } from 'manifold-3d';
import { loadManifold } from './loadManifold';
import type { TriangleMesh } from './triangleMesh';

/**
 * Input: a welded mesh. Output: 'NoError', or Manifold's reason ('NotManifold', 'NonFiniteVertex'...).
 * Side effect: loads the Manifold WASM (loadManifold.ts).
 * Trap: this is not the label. Manifold says nothing about self-intersection, volume sign or part count, and
 * it is async; validateGeometry is the plain, synchronous measurement and decideExportLabel reads only that.
 * Nothing in the app calls this yet: it runs in the tests, until the union (spec §07 step 7) needs its preflight.
 */
export async function checkManifoldStatus(mesh: TriangleMesh): Promise<ErrorStatus> {
  const wasm = await loadManifold();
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
