// Packs files into a zip with no compression ("stored"), so a 3MF or a bundle needs no zip dependency.
// Trap: nothing is compressed. A 3MF of a detailed dog is tens of megabytes of text; if that matters, add
// deflate here (CompressionStream in the worker) rather than a library.

export interface ZipEntry {
  path: string;
  bytes: Uint8Array;
}

const CRC_TABLE = Uint32Array.from({ length: 256 }, (_, byte) => {
  let crc = byte;
  for (let bit = 0; bit < 8; bit++) crc = crc & 1 ? (crc >>> 1) ^ 0xedb88320 : crc >>> 1;
  return crc;
});

function crc32(bytes: Uint8Array): number {
  let crc = 0xffffffff;
  for (const byte of bytes) crc = CRC_TABLE[(crc ^ byte) & 0xff] ^ (crc >>> 8);
  return (crc ^ 0xffffffff) >>> 0;
}

const LOCAL_HEADER_BYTES = 30;
const CENTRAL_HEADER_BYTES = 46;
const END_RECORD_BYTES = 22;
const UTF8_NAMES = 0x0800;
// Every entry is dated 1980-01-01, the zip epoch, so the same input always gives the same bytes.
const DOS_DATE = 0x0021;

/**
 * Input: the files, in the order they should appear. Output: the zip's bytes. Pure.
 * Trap: sizes and offsets are 32-bit; past 4 GB the zip is silently wrong. An export is far below that.
 */
export function writeStoredZip(entries: ZipEntry[]): Uint8Array<ArrayBuffer> {
  const names = entries.map((entry) => new TextEncoder().encode(entry.path));
  const dataBytes = entries.reduce((sum, entry, i) => sum + LOCAL_HEADER_BYTES + names[i].length + entry.bytes.length, 0);
  const directoryBytes = names.reduce((sum, name) => sum + CENTRAL_HEADER_BYTES + name.length, 0);
  const zip = new Uint8Array(dataBytes + directoryBytes + END_RECORD_BYTES);
  const view = new DataView(zip.buffer);

  // The fields a local header and a directory header share, written at `at`: 26 bytes, then the name follows.
  const writeShared = (at: number, i: number, crc: number): void => {
    view.setUint16(at, 20, true); // version needed: 2.0
    view.setUint16(at + 2, UTF8_NAMES, true);
    view.setUint16(at + 4, 0, true); // method: stored
    view.setUint16(at + 6, 0, true); // time
    view.setUint16(at + 8, DOS_DATE, true);
    view.setUint32(at + 10, crc, true);
    view.setUint32(at + 14, entries[i].bytes.length, true); // compressed size
    view.setUint32(at + 18, entries[i].bytes.length, true); // real size
    view.setUint16(at + 22, names[i].length, true);
  };

  let offset = 0;
  let directoryOffset = dataBytes;
  entries.forEach((entry, i) => {
    const crc = crc32(entry.bytes);
    view.setUint32(directoryOffset, 0x02014b50, true);
    view.setUint16(directoryOffset + 4, 20, true); // version made by
    writeShared(directoryOffset + 6, i, crc);
    view.setUint32(directoryOffset + 42, offset, true);
    zip.set(names[i], directoryOffset + CENTRAL_HEADER_BYTES);
    directoryOffset += CENTRAL_HEADER_BYTES + names[i].length;

    view.setUint32(offset, 0x04034b50, true);
    writeShared(offset + 4, i, crc);
    zip.set(names[i], offset + LOCAL_HEADER_BYTES);
    zip.set(entry.bytes, offset + LOCAL_HEADER_BYTES + names[i].length);
    offset += LOCAL_HEADER_BYTES + names[i].length + entry.bytes.length;
  });

  view.setUint32(directoryOffset, 0x06054b50, true);
  view.setUint16(directoryOffset + 8, entries.length, true); // entries on this disk
  view.setUint16(directoryOffset + 10, entries.length, true); // entries in all
  view.setUint32(directoryOffset + 12, directoryBytes, true);
  view.setUint32(directoryOffset + 16, dataBytes, true);
  return zip;
}
