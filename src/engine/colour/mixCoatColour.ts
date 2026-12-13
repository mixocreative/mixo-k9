// Colours the coat (spec §04B "Composition rule", the first two layers): base colour, its lightness, and the
// lighter belly. Pure: hex and the mesh's authored vertex colours in, linear RGB per vertex out.
// Every colour is stored as sRGB hex; mixing runs in linear light; lightness moves OKLab L.
import { BELLY_LIFT_L, LIGHTNESS_RANGE_L } from '../limits';

export type Rgb = [number, number, number];

export interface CoatColour {
  /** sRGB hex ("#c8a165"), or null for the breed's own authored coat colour. */
  baseHex: string | null;
  /** −1…1: darker to lighter, a share of LIGHTNESS_RANGE_L. */
  lightness: number;
  lighterBelly: boolean;
}

const toLinear = (srgb: number) => (srgb <= 0.04045 ? srgb / 12.92 : ((srgb + 0.055) / 1.055) ** 2.4);

/** "#rrggbb" to linear-light RGB, each 0…1. */
export function hexToLinear(hex: string): Rgb {
  const value = parseInt(hex.slice(1), 16);
  return [toLinear((value >> 16) / 255), toLinear(((value >> 8) & 255) / 255), toLinear((value & 255) / 255)];
}

/** Moves a linear RGB colour's OKLab lightness by `deltaL` (L runs 0…1), keeping its hue and chroma; the result is clamped to 0…1. */
export function shiftLightness([r, g, b]: Rgb, deltaL: number): Rgb {
  // Björn Ottosson's OKLab, linear sRGB in and out.
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  const L = Math.min(1, Math.max(0, 0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s + deltaL));
  const A = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s;
  const B = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s;
  const [l3, m3, s3] = [(L + 0.3963377774 * A + 0.2158037573 * B) ** 3, (L - 0.1055613458 * A - 0.0638541728 * B) ** 3, (L - 0.0894841775 * A - 1.291485548 * B) ** 3];
  const clamp = (value: number) => Math.min(1, Math.max(0, value));
  return [
    clamp(4.0767416621 * l3 - 3.3077115913 * m3 + 0.2309699292 * s3),
    clamp(-1.2684380046 * l3 + 2.6097574011 * m3 - 0.3413193965 * s3),
    clamp(-0.0041960863 * l3 - 0.7034186147 * m3 + 1.707614701 * s3),
  ];
}

const luminance = (colours: Float32Array, at: number) => 0.2126 * colours[at] + 0.7152 * colours[at + 1] + 0.0722 * colours[at + 2];

const toSrgb = (linear: number) => (linear <= 0.0031308 ? linear * 12.92 : 1.055 * linear ** (1 / 2.4) - 0.055);
/** A linear-light channel (0…1) as an sRGB byte, and back. The byte is what a file and the paint layer store. */
export const linearToSrgb8 = (linear: number) => Math.round(Math.min(1, Math.max(0, toSrgb(linear))) * 255);
const SRGB8_TO_LINEAR = Float32Array.from({ length: 256 }, (_, byte) => toLinear(byte / 255));
export const srgb8ToLinear = (byte: number) => SRGB8_TO_LINEAR[byte];
export const linearToHex = (r: number, g: number, b: number) => `#${[r, g, b].map((channel) => linearToSrgb8(channel).toString(16).padStart(2, '0')).join('')}`;

/** What the authored vertex colours say about the mesh, read once per mesh (the sort is the slow part). */
export interface CoatMasks {
  /** The authored coat colour: the vertex of median brightness. */
  coat: Rgb;
  /** Per vertex, 0…1: how much it is belly. */
  belly: Float32Array;
  /** Per vertex, 0…1: 1 on the coat, lower on a fixed feature (nose, eyes, pads), which keeps that darkness on any coat. */
  dark: Float32Array;
}

/**
 * How the authored colours are read: the coat is the colour most of the dog wears (the vertex of median
 * brightness). A vertex brighter than the coat is belly, by how far it is toward the brightest vertex; a vertex
 * darker than the coat is a fixed feature (nose, eyes, pads).
 * shortcut: the belly comes from brightness because packages ship no `belly` region mask yet (manifest
 * `regions` is empty). Read the mask instead when one ships; this guess breaks on a breed with pale markings.
 * A mesh with no COLOR_0 (`authored` null) is all coat: no belly, no features.
 */
export function readCoatMasks(authored: Float32Array | null, vertexCount: number): CoatMasks {
  const belly = new Float32Array(vertexCount);
  const dark = new Float32Array(vertexCount).fill(1);
  if (!authored) return { coat: [0.5, 0.5, 0.5], belly, dark };
  const byBrightness = Uint32Array.from({ length: vertexCount }, (_, vertex) => vertex).sort((a, b) => luminance(authored, a * 3) - luminance(authored, b * 3));
  const coatVertex = byBrightness[vertexCount >> 1] * 3;
  const coatLum = luminance(authored, coatVertex) || 1;
  const bellySpan = luminance(authored, byBrightness[vertexCount - 1] * 3) - coatLum;
  for (let vertex = 0; vertex < vertexCount; vertex++) {
    const lum = luminance(authored, vertex * 3);
    belly[vertex] = bellySpan > 0 ? Math.min(1, Math.max(0, (lum - coatLum) / bellySpan)) : 0;
    dark[vertex] = Math.min(1, lum / coatLum);
  }
  return { coat: [authored[coatVertex], authored[coatVertex + 1], authored[coatVertex + 2]], belly, dark };
}

/** The two colours of the first layers: the picked (or authored) coat at its lightness, and the belly lifted from it. */
export function tintCoat(masks: CoatMasks, colour: CoatColour): { base: Rgb; belly: Rgb } {
  const base = shiftLightness(colour.baseHex ? hexToLinear(colour.baseHex) : masks.coat, Math.min(1, Math.max(-1, colour.lightness)) * LIGHTNESS_RANGE_L);
  return { base, belly: shiftLightness(base, BELLY_LIFT_L) };
}

/**
 * Input: the mesh's authored colours (r, g, b per vertex, linear) and the person's choice.
 * Output: new r, g, b per vertex, linear. The input is not changed.
 * Per the spec: out = base × (1 − belly) + lifted base × belly, times the feature's darkness (readCoatMasks).
 * The whole coat (pattern and paint too) is composeCoat.ts; this is its first two layers, kept for a mesh
 * that has nothing else to show (the preview LOD while the detail mesh loads).
 */
export function mixCoatColours(authored: Float32Array, colour: CoatColour): Float32Array {
  const masks = readCoatMasks(authored, authored.length / 3);
  const { base, belly } = tintCoat(masks, colour);
  const out = new Float32Array(authored.length);
  for (let vertex = 0, at = 0; at < authored.length; vertex++, at += 3) {
    const cover = colour.lighterBelly ? masks.belly[vertex] : 0;
    for (let channel = 0; channel < 3; channel++) out[at + channel] = (base[channel] + (belly[channel] - base[channel]) * cover) * masks.dark[vertex];
  }
  return out;
}
