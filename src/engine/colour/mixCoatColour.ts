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

/**
 * Input: the mesh's authored colours (r, g, b per vertex, linear) and the person's choice.
 * Output: new r, g, b per vertex, linear. The input is not changed.
 *
 * How the authored colours are read: the coat is the colour most of the dog wears (the vertex of median
 * brightness). A vertex brighter than the coat is belly, by how far it is toward the brightest vertex; a vertex
 * darker than the coat is a fixed feature (nose, eyes, pads) and keeps that share of darkness on any coat.
 * Then, per the spec: out = base × (1 − belly) + lifted base × belly, times the feature's darkness.
 * shortcut: the belly comes from brightness because packages ship no `belly` region mask yet (manifest
 * `regions` is empty). Read the mask instead when one ships; this guess breaks on a breed with pale markings.
 */
export function mixCoatColours(authored: Float32Array, colour: CoatColour): Float32Array {
  const count = authored.length / 3;
  const byBrightness = Array.from({ length: count }, (_, vertex) => vertex).sort((a, b) => luminance(authored, a * 3) - luminance(authored, b * 3));
  const coatVertex = byBrightness[count >> 1] * 3;
  const coatLum = luminance(authored, coatVertex) || 1;
  const bellySpan = luminance(authored, byBrightness[count - 1] * 3) - coatLum;

  const picked: Rgb = colour.baseHex ? hexToLinear(colour.baseHex) : [authored[coatVertex], authored[coatVertex + 1], authored[coatVertex + 2]];
  const base = shiftLightness(picked, Math.min(1, Math.max(-1, colour.lightness)) * LIGHTNESS_RANGE_L);
  const belly = shiftLightness(base, BELLY_LIFT_L);

  const out = new Float32Array(authored.length);
  for (let at = 0; at < authored.length; at += 3) {
    const lum = luminance(authored, at);
    const cover = colour.lighterBelly && bellySpan > 0 ? Math.min(1, Math.max(0, (lum - coatLum) / bellySpan)) : 0;
    const dark = Math.min(1, lum / coatLum);
    for (let channel = 0; channel < 3; channel++) out[at + channel] = (base[channel] + (belly[channel] - base[channel]) * cover) * dark;
  }
  return out;
}
