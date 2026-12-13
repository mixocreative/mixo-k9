// Composes the whole coat (spec §04B "Composition rule", DECISIONS D-COLOUR-1): base colour and lighter belly,
// then the pattern's layers, then the paint, then the fixed features (nose, eyes, pads) on top.
// Pure, per vertex of the DETAIL mesh, linear light. The viewport and the export both call exactly this on the
// same mesh, so what is seen is what the file holds.
import type { MeshData } from '../../contracts/meshData';
import { hexToLinear, readCoatMasks, srgb8ToLinear, tintCoat, type CoatColour, type CoatMasks } from './mixCoatColour';
import { unpackPaint, type PaintLayer } from './paintLayer';
import { evaluateStencilLayer, makeStencilMesh, type Stencil, type StencilMesh } from './stencil';

/** A pattern as a project holds it: the catalogue item's stencil COPIED in (spec §01 rule 5), the person's colours, the seed. */
export interface CoatPattern {
  /** The catalogue item it came from, `id@version`. For the screen only: the stencil below is what is drawn. */
  ref: string;
  stencil: Stencil;
  /** sRGB hex by slot id. A slot not listed wears the stencil's own colour. */
  colours: Record<string, string>;
  seed: number;
}

export interface Coat extends CoatColour {
  pattern: CoatPattern | null;
  paint: PaintLayer | null;
}

/** Layers one to three: r, g, b per vertex, before paint and before the features darken it. */
export function composeUnderPaint(masks: CoatMasks, stencilMesh: StencilMesh, coat: Coat): Float32Array {
  const { base, belly } = tintCoat(masks, coat);
  const count = masks.dark.length;
  const out = new Float32Array(count * 3);
  for (let vertex = 0; vertex < count; vertex++) {
    const cover = coat.lighterBelly ? masks.belly[vertex] : 0;
    for (let channel = 0; channel < 3; channel++) out[vertex * 3 + channel] = base[channel] + (belly[channel] - base[channel]) * cover;
  }
  for (const layer of coat.pattern?.stencil.layers ?? []) {
    const slot = coat.pattern!.stencil.slots.find((candidate) => candidate.id === layer.slot);
    if (!slot) continue;
    const colour = hexToLinear(coat.pattern!.colours[slot.id] ?? slot.hex);
    const cover = evaluateStencilLayer(layer, stencilMesh, coat.pattern!.seed);
    for (let vertex = 0; vertex < count; vertex++) {
      for (let channel = 0; channel < 3; channel++) out[vertex * 3 + channel] += (colour[channel] - out[vertex * 3 + channel]) * cover[vertex];
    }
  }
  return out;
}

/**
 * The last two layers, into `out` (r, g, b per vertex): the paint over `under` by its coverage, times the
 * feature's darkness. With `vertices`, only those are written: a dab changes a few hundred, not the dog.
 */
export function layPaint(under: Float32Array, dark: Float32Array, dense: Uint8Array, out: Float32Array, vertices?: ArrayLike<number>): void {
  const count = vertices ? vertices.length : dark.length;
  for (let n = 0; n < count; n++) {
    const vertex = vertices ? vertices[n] : n;
    const alpha = dense[vertex * 4 + 3] / 255;
    for (let channel = 0; channel < 3; channel++) {
      const coat = under[vertex * 3 + channel];
      out[vertex * 3 + channel] = (coat + (srgb8ToLinear(dense[vertex * 4 + channel]) - coat) * alpha) * dark[vertex];
    }
  }
}

/**
 * Input: the detail mesh, the coat, and the mesh's `topologyRevision` (the paint's key, paintLayer.ts).
 * Output: r, g, b per vertex, linear light.
 */
export function composeCoat(mesh: MeshData, coat: Coat, topologyRevision: string): Float32Array {
  const masks = readCoatMasks(mesh.colours, mesh.positions.length / 3);
  const under = composeUnderPaint(masks, makeStencilMesh(mesh), coat);
  const out = new Float32Array(under.length);
  layPaint(under, masks.dark, unpackPaint(coat.paint, mesh.positions, topologyRevision).dense, out);
  return out;
}
