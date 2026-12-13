// Reads back a 3MF this app wrote: its vertices, triangles and, if it is a full-colour file, each triangle
// corner's colour. For the tests and the browser walk, which must see the colours IN THE FILE.
// Trap: not a 3MF reader. It reads a zip stored without compression and the exact XML writeThreeMf.ts writes;
// a slicer's 3MF will not parse. Imported only by tests.
import { THREE_MF_MODEL_PATH } from './writeThreeMf';

export interface ReadThreeMf {
  positions: Float32Array;
  indices: Uint32Array;
  /** sRGB `#RRGGBB` per triangle corner (three per triangle), or null for a shape-only file. */
  cornerColours: string[] | null;
}

export function readThreeMf(file: Uint8Array): ReadThreeMf {
  const view = new DataView(file.buffer, file.byteOffset, file.byteLength);
  let xml = '';
  for (let at = 0; view.getUint32(at, true) === 0x04034b50;) {
    const [size, nameLength] = [view.getUint32(at + 18, true), view.getUint16(at + 26, true)];
    const start = at + 30 + nameLength;
    if (new TextDecoder().decode(file.subarray(at + 30, start)) === THREE_MF_MODEL_PATH) xml = new TextDecoder().decode(file.subarray(start, start + size));
    at = start + size;
  }
  if (!xml) throw new Error('readThreeMf: no model part in the file');
  const positions = Array.from(xml.matchAll(/<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"\/>/g), (match) => [Number(match[1]), Number(match[2]), Number(match[3])]).flat();
  const palette = Array.from(xml.matchAll(/<m:color color="(#[0-9A-F]{6})"\/>/g), (match) => match[1]);
  const indices: number[] = [];
  const cornerColours: string[] = [];
  for (const match of xml.matchAll(/<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"(?: pid="2" p1="(\d+)"(?: p2="(\d+)" p3="(\d+)")?)?\/>/g)) {
    indices.push(Number(match[1]), Number(match[2]), Number(match[3]));
    // p2 and p3 left out mean "the same as p1" (Materials extension).
    if (match[4] !== undefined) cornerColours.push(palette[Number(match[4])], palette[Number(match[5] ?? match[4])], palette[Number(match[6] ?? match[4])]);
  }
  return { positions: Float32Array.from(positions), indices: Uint32Array.from(indices), cornerColours: palette.length ? cornerColours : null };
}
