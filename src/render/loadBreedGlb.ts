// Loads one breed GLB into the scene at its real size and hands back what later steps drive: the skeleton
// (pose) and the morph target manager (fit). Nothing here scales or centres the dog (spec §03A: a GLB is metres,
// the runtime is metres, the camera does the framing).
import '@babylonjs/loaders/glTF/2.0';
import type { Skeleton } from '@babylonjs/core/Bones/skeleton';
import { ImportMeshAsync } from '@babylonjs/core/Loading/sceneLoader';
import type { AbstractMesh } from '@babylonjs/core/Meshes/abstractMesh';
import type { MorphTargetManager } from '@babylonjs/core/Morph/morphTargetManager';
import type { Scene } from '@babylonjs/core/scene';
import type { BoundsM } from './frameCamera';

export interface LoadedBreed {
  /** The loader's `__root__`; disposing it removes the whole dog. */
  root: AbstractMesh;
  /** The skinned body: the first mesh with a skeleton. */
  body: AbstractMesh | null;
  skeleton: Skeleton | null;
  morphTargetManager: MorphTargetManager | null;
  /** Trap: the bounds of the authored rest shape. Babylon does not refresh them for a pose or a morph. */
  boundsM: BoundsM;
  dispose(): void;
}

/**
 * Input: a scene already set right-handed, and the GLB's URL. Output: the loaded breed. Rejects if the file is
 * missing or not a GLB. Side effects: adds the dog's nodes, meshes, skeleton and materials to the scene.
 * Trap: the scene must be right-handed BEFORE this runs (spec §03), or `__root__` gets a mirror and a half turn.
 */
export async function loadBreedGlb(scene: Scene, url: string): Promise<LoadedBreed> {
  // The extension is named because a package URL may not end in .glb (a hashed name, a blob).
  const { meshes, skeletons } = await ImportMeshAsync(url, scene, { pluginExtension: '.glb' });
  const root = meshes[0];
  const body = meshes.find((mesh) => mesh.skeleton) ?? null;
  const { min, max } = root.getHierarchyBoundingVectors(true);
  return {
    root,
    body,
    skeleton: body?.skeleton ?? skeletons[0] ?? null,
    morphTargetManager: meshes.find((mesh) => mesh.morphTargetManager)?.morphTargetManager ?? null,
    boundsM: { min: [min.x, min.y, min.z], max: [max.x, max.y, max.z] },
    dispose: () => root.dispose(false, true),
  };
}
