// Draws the swapped ear and tail parts (D-PARTS-1) as one plain mesh beside the body. The engine has already
// fitted and posed them (src/engine/parts/): this file only hands the triangles to Babylon.
import { VertexBuffer } from '@babylonjs/core/Buffers/buffer';
import type { AbstractMesh } from '@babylonjs/core/Meshes/abstractMesh';
import { Mesh } from '@babylonjs/core/Meshes/mesh';
import { VertexData } from '@babylonjs/core/Meshes/mesh.vertexData';
import type { Scene } from '@babylonjs/core/scene';

/** Posed triangles in metres, in the dog's space: x, y, z per vertex and three vertex numbers per triangle. */
export interface PartsShape { positions: Float32Array; indices: Uint32Array }
export type PartsOnShow = Mesh;

/**
 * Input: the scene, the parts mesh on show (or null), the dog's body, the new shape (null takes the parts
 * away) and their colours, r, g, b per vertex in linear light. Output: the mesh now on show, or null. Side effects: makes, refills or disposes it.
 * Trap: not skinned by Babylon, unlike the body. A part turns about its own joints, which are not the breed's
 * (src/engine/parts/fitPart.ts), so the engine poses it on the CPU and every pose change comes through here.
 * It is small (a few thousand vertices), so that costs less than the body's own evaluation.
 * Trap: it wears the body's material, so it is lit and coloured as the coat; that material reads vertex
 * colours, hence the colour buffer and not a material colour.
 */
export function showParts(scene: Scene, onShow: PartsOnShow | null, body: AbstractMesh | null, shape: PartsShape | null, rgb: Float32Array | null): PartsOnShow | null {
  if (!shape || !body || !rgb) {
    onShow?.dispose();
    return null;
  }
  const mesh = onShow ?? new Mesh('parts', scene);
  mesh.material = body.material;
  const data = new VertexData();
  data.positions = shape.positions;
  data.indices = shape.indices;
  data.normals = new Float32Array(shape.positions.length);
  VertexData.ComputeNormals(shape.positions, shape.indices, data.normals, { useRightHandedSystem: scene.useRightHandedSystem });
  data.applyToMesh(mesh, true);
  const count = shape.positions.length / 3;
  const rgba = new Float32Array(count * 4).fill(1);
  for (let vertex = 0; vertex < count; vertex++) rgba.set(rgb.subarray(vertex * 3, vertex * 3 + 3), vertex * 4);
  mesh.setVerticesData(VertexBuffer.ColorKind, rgba, true, 4);
  return mesh;
}
