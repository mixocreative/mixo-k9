// Loads one breed GLB into the scene at its real size and hands back what later steps drive: the skeleton
// (pose) and the morph target manager (fit). Nothing here scales or centres the dog (spec §03A: a GLB is metres,
// the runtime is metres, the camera does the framing).
import '@babylonjs/loaders/glTF/2.0';
import type { Skeleton } from '@babylonjs/core/Bones/skeleton';
import { ImportMeshAsync } from '@babylonjs/core/Loading/sceneLoader';
import type { AbstractMesh } from '@babylonjs/core/Meshes/abstractMesh';
import type { MorphTarget } from '@babylonjs/core/Morph/morphTarget';
import type { TransformNode } from '@babylonjs/core/Meshes/transformNode';
import type { Scene } from '@babylonjs/core/scene';
import type { BoundsM } from './frameCamera';

export interface LoadedBreed {
  /** The loader's `__root__`; disposing it removes the whole dog. */
  root: AbstractMesh;
  /** The skinned body: the first mesh with a skeleton. */
  body: AbstractMesh | null;
  skeleton: Skeleton | null;
  /** The body's shape keys by name, each starting at 0 (see the trap in loadBreedGlb). */
  morphTargets: Map<string, MorphTarget>;
  /** The node that carries each bone, by bone name: setting its rotationQuaternion poses the bone. */
  joints: Map<string, TransformNode>;
  /** Trap: the bounds of the authored rest shape. Babylon does not refresh them for a pose or a morph. */
  boundsM: BoundsM;
  /** The body's colours as last painted (r, g, b, a per vertex), kept so a brush dab rewrites only its own vertices. */
  rgba: Float32Array | null;
  dispose(): void;
}

/**
 * Input: a scene already set right-handed, and the GLB's URL or bytes. Output: the loaded breed. Rejects if the
 * file is missing or not a GLB. Side effects: adds the dog's nodes, meshes, skeleton and materials to the scene.
 * Trap: the scene must be right-handed BEFORE this runs (spec §03), or `__root__` gets a mirror and a half turn.
 */
export async function loadBreedGlb(scene: Scene, source: string | ArrayBuffer): Promise<LoadedBreed> {
  // The extension is named because the source may be bytes, or a URL that does not end in .glb.
  const { meshes, skeletons } = await ImportMeshAsync(typeof source === 'string' ? source : new Uint8Array(source), scene, { pluginExtension: '.glb' });
  const root = meshes[0];
  const body = meshes.find((mesh) => mesh.skeleton) ?? null;
  const skeleton = body?.skeleton ?? skeletons[0] ?? null;
  const manager = meshes.find((mesh) => mesh.morphTargetManager)?.morphTargetManager;

  // Trap (a known bug of the Blender export): the GLB stores every shape key with a default weight of 1, so a
  // freshly loaded dog shows all its fit extremes at once (slim AND stocky, short AND long legs). Every weight
  // is put to 0 here, before the first frame; the fit then sets what the person chose. Do not remove this when
  // the exporter is fixed without checking a package built before the fix.
  const morphTargets = new Map<string, MorphTarget>();
  for (let i = 0; i < (manager?.numTargets ?? 0); i++) {
    const target = manager!.getTarget(i);
    target.influence = 0;
    morphTargets.set(target.name, target);
  }
  const joints = new Map<string, TransformNode>();
  for (const bone of skeleton?.bones ?? []) {
    const node = bone.getTransformNode();
    if (node) joints.set(bone.name, node);
  }

  // After the weights are zeroed, so the box is the authored rest shape and not the sum of every shape key.
  body?.refreshBoundingInfo({ applyMorph: true });
  const { min, max } = root.getHierarchyBoundingVectors(true);
  return {
    root,
    body,
    skeleton,
    morphTargets,
    joints,
    boundsM: { min: [min.x, min.y, min.z], max: [max.x, max.y, max.z] },
    rgba: null,
    dispose: () => root.dispose(false, true),
  };
}
