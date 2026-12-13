// Writes a mesh as a GLB (binary glTF 2.0): the second file that carries the coat's colours, as the vertex
// colours (COLOR_0) every 3D viewer, Blender and game engine reads. For looking at and sharing the painted dog,
// and for print services that take glTF; a slicer wants the STL or the 3MF.
import { Document, WebIO } from '@gltf-transform/core';
import { MM_PER_M } from '../limits';
import type { TriangleMesh } from './triangleMesh';

/**
 * Input: a mesh in millimetres, and r, g, b per vertex in linear light (null: shape only). Output: the .glb's bytes.
 * Trap: glTF is metres, by its specification, so the millimetre print copy is divided back by 1000 here and a
 * viewer shows the dog at its print size. Do not write millimetres: every importer would make it a metre tall.
 * Trap: COLOR_0 is linear, exactly as the engine holds it. Converting to sRGB first shows the coat too pale.
 */
export async function writeGlb(meshMm: TriangleMesh, rgb: Float32Array | null): Promise<Uint8Array> {
  const document = new Document();
  const buffer = document.createBuffer();
  const primitive = document.createPrimitive()
    .setAttribute('POSITION', document.createAccessor().setType('VEC3').setArray(meshMm.positions.map((mm) => mm / MM_PER_M)).setBuffer(buffer))
    .setIndices(document.createAccessor().setType('SCALAR').setArray(new Uint32Array(meshMm.indices)).setBuffer(buffer))
    // Without a material a viewer shows glTF's default, a full metal: a matte coat instead.
    .setMaterial(document.createMaterial('coat').setMetallicFactor(0).setRoughnessFactor(0.9));
  if (rgb) primitive.setAttribute('COLOR_0', document.createAccessor().setType('VEC3').setArray(new Float32Array(rgb)).setBuffer(buffer));
  document.createScene().addChild(document.createNode('dog').setMesh(document.createMesh('dog').addPrimitive(primitive)));
  return new WebIO().writeBinary(document);
}
