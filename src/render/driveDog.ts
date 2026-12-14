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
  /** 3 per joint, in the parent's frame: DogState.localTranslations. */
  localTranslations: Float32Array;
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
    const node = dog.joints.get(name);
    node?.rotationQuaternion?.set(x, y, z, w);
    // The rest offset for every joint but a dragged body (Drag paws), and wherever placeViewportBones puts the
    // bones of a fitted dog: set each time, so an Undo or a fit slider back at the middle puts it back.
    node?.position.set(drive.localTranslations[joint * 3], drive.localTranslations[joint * 3 + 1], drive.localTranslations[joint * 3 + 2]);
  });
  // The loader's __root__ carries the whole dog; in a right-handed scene it has no transform of its own.
  dog.root.position.y = drive.liftM;
}

/**
 * Input: r, g, b per vertex in linear light, in the GLB's vertex order, and optionally the vertices that
 * changed (a brush dab). Side effect: replaces the body's vertex colours. Does nothing (with a console warning)
 * if the count does not match: colours on the wrong vertices would look like a rendering bug, not a data one.
 * With `vertices`, only those are copied on the CPU; the buffer still goes to the GPU whole, which for a
 * hundred thousand vertices is well under a millisecond and needs no bookkeeping of dirty ranges.
 */
export function paintDog(dog: LoadedBreed, rgb: Float32Array, vertices?: ArrayLike<number>): void {
  const count = rgb.length / 3;
  if (!dog.body || dog.body.getTotalVertices() !== count) {
    console.warn('[viewport] coat colours do not match the mesh; left as authored');
    return;
  }
  const fresh = !dog.rgba;
  const rgba = (dog.rgba ??= new Float32Array(count * 4).fill(1));
  const copy = (vertex: number) => rgba.set(rgb.subarray(vertex * 3, vertex * 3 + 3), vertex * 4);
  if (vertices && !fresh) for (let n = 0; n < vertices.length; n++) copy(vertices[n]);
  else for (let vertex = 0; vertex < count; vertex++) copy(vertex);
  // The first time replaces the GLB's own colour buffer (which may be bytes, or three wide) with an updatable one.
  if (fresh) dog.body.setVerticesData(VertexBuffer.ColorKind, rgba, true, 4);
  else dog.body.updateVerticesData(VertexBuffer.ColorKind, rgba);
}

/**
 * Input: the triangles the body is drawn with, as vertex numbers in the GLB's vertex order: the mesh's own, or
 * those left when a swapped part hides the breed's own ear or tail (src/engine/parts/cutOwnSkin.ts).
 * Side effect: replaces the body's index buffer. The vertices, their skin and their morphs are untouched.
 */
export function cutBody(dog: LoadedBreed, indices: Uint32Array): void {
  dog.body?.setIndices(indices, null);
}
