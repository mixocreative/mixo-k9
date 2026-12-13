import { crc32 } from 'node:zlib';
import { expect, test } from 'vitest';
import { exportCubeAt } from './testMeshes';
import { writeStoredZip } from './writeStoredZip';
import { THREE_MF_MODEL_PATH, writeThreeMf } from './writeThreeMf';

// Reads a store-only zip by walking its local headers; enough to check our own writer, not a zip library.
function readStoredZip(zip: Uint8Array): Map<string, Uint8Array> {
  const view = new DataView(zip.buffer, zip.byteOffset, zip.byteLength);
  const files = new Map<string, Uint8Array>();
  let at = 0;
  while (view.getUint32(at, true) === 0x04034b50) {
    const [size, nameLength] = [view.getUint32(at + 18, true), view.getUint16(at + 26, true)];
    const bytes = zip.subarray(at + 30 + nameLength, at + 30 + nameLength + size);
    expect(view.getUint32(at + 14, true)).toBe(crc32(bytes));
    files.set(new TextDecoder().decode(zip.subarray(at + 30, at + 30 + nameLength)), bytes);
    at += 30 + nameLength + size;
  }
  expect(view.getUint32(at, true)).toBe(0x02014b50); // the directory starts where the files end
  return files;
}

test('the zip directory lists every file at its offset, with checksums Node agrees with', () => {
  const entries = [
    { path: 'a.txt', bytes: new TextEncoder().encode('hello') },
    { path: 'dir/b.bin', bytes: new Uint8Array([0, 255, 7]) },
  ];
  const zip = writeStoredZip(entries);
  expect([...readStoredZip(zip)]).toEqual(entries.map((entry) => [entry.path, entry.bytes]));

  const view = new DataView(zip.buffer);
  const end = zip.length - 22;
  expect(view.getUint32(end, true)).toBe(0x06054b50);
  expect(view.getUint16(end + 10, true)).toBe(2);
  const directory = view.getUint32(end + 16, true);
  expect(view.getUint32(directory, true)).toBe(0x02014b50);
  expect(view.getUint32(directory + 42, true)).toBe(0); // first file starts the zip
  const secondHeader = directory + 46 + 'a.txt'.length;
  expect(view.getUint32(view.getUint32(secondHeader + 42, true), true)).toBe(0x04034b50);
  expect(writeStoredZip(entries)).toEqual(zip); // same input, same bytes
});

test('the 3MF holds the model in millimetres with every vertex and triangle unchanged', () => {
  const meshMm = exportCubeAt(10);
  const files = readStoredZip(writeThreeMf(meshMm));
  expect([...files.keys()]).toEqual(['[Content_Types].xml', '_rels/.rels', THREE_MF_MODEL_PATH]);
  expect(new TextDecoder().decode(files.get('_rels/.rels'))).toContain(`Target="/${THREE_MF_MODEL_PATH}"`);

  const model = new TextDecoder().decode(files.get(THREE_MF_MODEL_PATH));
  expect(model).toContain('unit="millimeter"');
  const numbers = (pattern: RegExp): number[] => [...model.matchAll(pattern)].flatMap((match) => match.slice(1).map(Number));
  expect(new Float32Array(numbers(/<vertex x="(.+?)" y="(.+?)" z="(.+?)"\/>/g))).toEqual(meshMm.positions);
  expect(new Uint32Array(numbers(/<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"\/>/g))).toEqual(meshMm.indices);
});
