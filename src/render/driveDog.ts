// Drives the loaded dog in the scene from the engine's resolved state: morph weights (fit), bone rotations and
// the floor lift (pose), vertex colours (coat). The engine decides every number; this file only hands them to
// Babylon, which skins and morphs on the GPU (spec §01: "Babylon may GPU-skin the preview").
import { VertexBuffer } from '@babylonjs/core/Buffers/buffer';
import type { LoadedBreed } from './loadBreedGlb';

/** What src/engine/resolveDogState.ts resolved, named so Babylon's own ordering of bones and morphs never matters. */
export interface DogDrive {
  morphNames: readonly string[];
  morphWeights: ArrayLike<number>;
  jointNames: readonly string[];
  /** 4 per joint (xyzw), in the parent's frame. */
  localRotations: Float32Array;
  liftM: number;
}

/**
 * Side effects: sets every named morph's influence and every named bone's rotation, and raises the dog by the lift.
 * A name the GLB lacks is skipped. Trap: bones are matched by NAME, not index: Babylon builds its bone list in
 * its own order, and the manifest's boneMap is the identity today (rig id = node name); a package that renames
 * nodes needs the map applied here and in readBreedMesh.
 */
export function driveDog(dog: LoadedBreed, drive: DogDrive): void {
  drive.morphNames.forEach((name, i) => {
    const target = dog.morphTargets.get(name);
    if (target) target.influence = drive.morphWeights[i] ?? 0;
  });
  drive.jointNames.forEach((name, joint) => {
    const [x, y, z, w] = drive.localRotations.subarray(joint * 4, joint * 4 + 4);
    dog.joints.get(name)?.rotationQuaternion?.set(x, y, z, w);
  });
  // The loader's __root__ carries the whole dog; in a right-handed scene it has no transform of its own.
  dog.root.position.y = drive.liftM;
}

/**
 * Input: r, g, b per vertex in linear light, in the GLB's vertex order. Side effect: replaces the body's vertex
 * colours. Does nothing (with a console warning) if the count does not match: colours on the wrong vertices
 * would look like a rendering bug, not a data one.
 */
export function paintDog(dog: LoadedBreed, rgb: Float32Array): void {
  if (!dog.body || dog.body.getTotalVertices() !== rgb.length / 3) {
    console.warn('[viewport] coat colours do not match the mesh; left as authored');
    return;
  }
  const rgba = new Float32Array((rgb.length / 3) * 4).fill(1);
  for (let vertex = 0; vertex < rgb.length / 3; vertex++) rgba.set(rgb.subarray(vertex * 3, vertex * 3 + 3), vertex * 4);
  dog.body.setVerticesData(VertexBuffer.ColorKind, rgba, true, 4);
}

/**
 * Input: the triangles the body is drawn with, as vertex numbers in the GLB's vertex order: the mesh's own, or
 * those left when a swapped part hides the breed's own ear or tail (src/engine/parts/cutOwnSkin.ts).
 * Side effect: replaces the body's index buffer. The vertices, their skin and their morphs are untouched.
 */
export function cutBody(dog: LoadedBreed, indices: Uint32Array): void {
  dog.body?.setIndices(indices, null);
}
