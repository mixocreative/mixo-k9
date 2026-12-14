// Colour in the file: the transfer onto the vertices that are written, the full-colour 3MF and GLB, and the
// whole pipeline keeping a painted coat through a plain export and through a rebuild.
import { WebIO } from '@gltf-transform/core';
import { expect, test } from 'vitest';
import type { ExportSnapshot } from '../../contracts/exportSnapshot';
import { hexToLinear, linearToHex } from '../colour/mixCoatColour';
import { packPaint } from '../colour/paintLayer';
import { makeTestRig } from '../testRig';
import { readThreeMf } from './readThreeMf';
import { runExportPipeline } from './runExportPipeline';
import { makeBox, makeFoldedTube } from './testMeshes';
import { transferColours } from './transferColour';
import { writeGlb } from './writeGlb';
import { THREE_MF_MATERIALS_NS, writeThreeMf } from './writeThreeMf';

const RED = hexToLinear('#ff0000');
const BLUE = hexToLinear('#0000ff');

test('a target on a source vertex takes that vertex\'s colour exactly; between two it is mixed; off the surface it takes the nearest point\'s', () => {
  // One triangle: red at the origin, blue at the other two corners.
  const source = { positions: Float32Array.from([0, 0, 0, 2, 0, 0, 0, 2, 0]), indices: Uint32Array.from([0, 1, 2]) };
  const rgb = Float32Array.from([...RED, ...BLUE, ...BLUE]);
  const out = transferColours(source, rgb, Float32Array.from([0, 0, 0, 2, 0, 0, 1, 0, 0, 1, 0, 5, -3, -3, 0]));
  const colour = (target: number) => Array.from(out.subarray(target * 3, target * 3 + 3));
  expect(colour(0)).toEqual(RED);
  expect(colour(1)).toEqual(BLUE);
  expect(colour(2)).toEqual([0.5, 0, 0.5]);
  expect(colour(3)).toEqual([0.5, 0, 0.5]); // straight above the edge's middle
  expect(colour(4)).toEqual(RED); // past the corner: the corner
});

test('a target in the middle of a long triangle takes that triangle\'s colour, not a nearer vertex\'s of another', () => {
  // A long red triangle, and a small blue one hovering over its middle: stretched skin beside a marking.
  const source = {
    positions: Float32Array.from([0, 0, 0, 10, 0, 0, 0, 10, 0, 3, 3, 1, 3.5, 3, 1, 3, 3.5, 1]),
    indices: Uint32Array.from([0, 1, 2, 3, 4, 5]),
  };
  const rgb = Float32Array.from([...RED, ...RED, ...RED, ...BLUE, ...BLUE, ...BLUE]);
  // 0.1 above the red triangle and 0.9 under a blue vertex, which is the nearest vertex by far.
  expect(Array.from(transferColours(source, rgb, Float32Array.from([3.2, 3.2, 0.1])))).toEqual(RED);
});

test('a full-colour 3MF names the materials extension, each colour once, and every corner\'s colour', () => {
  const box = makeBox([0, 0, 0], [10, 20, 30]);
  const rgb = Float32Array.from({ length: 24 }, (_, i) => (Math.floor(i / 3) < 4 ? RED : BLUE)[i % 3]); // z = min red, z = max blue
  const file = writeThreeMf(box, rgb);
  const text = new TextDecoder().decode(file);
  expect(text).toContain(`xmlns:m="${THREE_MF_MATERIALS_NS}"`);
  expect(text.match(/<m:color /g)).toHaveLength(2);
  expect(text).toContain('<m:color color="#FF0000"/>');
  // A face of one colour names it once; a face across both names three.
  expect(text).toContain('<triangle v1="0" v2="2" v3="1" pid="2" p1="0"/>');
  expect(text).toContain('<triangle v1="0" v2="1" v3="5" pid="2" p1="0" p2="0" p3="1"/>');

  const read = readThreeMf(file);
  expect(read.positions).toEqual(box.positions);
  expect(read.indices).toEqual(box.indices);
  expect(read.cornerColours).toEqual(Array.from(box.indices, (vertex) => (vertex < 4 ? '#FF0000' : '#0000FF')));
  // Without colours the file is the plain one: no extension, no property on any triangle.
  const plain = new TextDecoder().decode(writeThreeMf(box));
  expect(plain).not.toContain('xmlns:m');
  expect(plain).not.toContain('pid=');
  expect(readThreeMf(writeThreeMf(box)).cornerColours).toBeNull();
});

test('a GLB holds the mesh in metres with the colours as COLOR_0, linear', async () => {
  const box = makeBox([0, 0, 0], [10, 20, 30]);
  const rgb = Float32Array.from({ length: 24 }, (_, i) => (Math.floor(i / 3) < 4 ? RED : BLUE)[i % 3]);
  const document = await new WebIO().readBinary(await writeGlb(box, rgb));
  const [primitive] = document.getRoot().listMeshes()[0].listPrimitives();
  expect(primitive.getAttribute('POSITION')!.getMax([])).toEqual([0.01, 0.02, 0.03].map(Math.fround));
  expect(Array.from(primitive.getAttribute('COLOR_0')!.getArray()!)).toEqual(Array.from(rgb));
  expect(Array.from(primitive.getIndices()!.getArray()!)).toEqual(Array.from(box.indices));
  const plain = await new WebIO().readBinary(await writeGlb(box, null));
  expect(plain.getRoot().listMeshes()[0].listPrimitives()[0].getAttribute('COLOR_0')).toBeNull();
});

// ---- the pipeline ----

type Snapshot = Omit<ExportSnapshot, 'detailGlb'>;
const REV = 'b'.repeat(64);
const snapshot = (change: Partial<Snapshot['export']>, colour: Partial<Snapshot['colour']> = {}): Snapshot => ({
  appVersion: '0.0.0',
  breed: { id: 'test-rig', assetRevision: 'a'.repeat(64), topologyRevision: REV },
  fit: {},
  parts: [],
  morphWeights: {},
  pose: null,
  colour: { baseHex: '#808080', lightness: 0, lighterBelly: false, pattern: null, paint: null, ...colour },
  export: { printProfile: 'fullColour', format: '3mf', size: { kind: 'target', dimension: 'height', mm: 80 }, ...change },
});

/** The rig with its top four vertices painted red. */
function paintedRig() {
  const rig = makeTestRig();
  const dense = new Uint8Array(8 * 4);
  for (let vertex = 0; vertex < 8; vertex++) if (rig.positions[vertex * 3 + 1] > 0.5) dense.set([255, 0, 0, 255], vertex * 4);
  return { rig, paint: packPaint(dense, rig.positions, REV) };
}

test('a painted dog exports a full-colour 3MF whose corners wear the paint, at the place it was painted', async () => {
  const { rig, paint } = paintedRig();
  const phases: string[] = [];
  const output = await runExportPipeline(rig, snapshot({}, { paint }), (phase) => phases.push(phase));
  expect(phases).toEqual(['shape', 'write', 'check', 'colour']);
  expect(output.report).toMatchObject({ label: 'printable', coloured: true, rebuiltVoxelMm: null });
  const read = readThreeMf(new Uint8Array(output.bytes));
  expect(read.indices).toHaveLength(36);
  read.indices.forEach((vertex, corner) => expect(read.cornerColours![corner], `corner ${corner}`).toBe(read.positions[vertex * 3 + 1] > 40 ? '#FF0000' : '#808080'));
});

test('STL stays shape only whatever the profile, and 3MF is shape only for resin and filament', async () => {
  const { rig, paint } = paintedRig();
  const stl = await runExportPipeline(rig, snapshot({ format: 'stl' }, { paint }));
  expect(stl.report.coloured).toBe(false);
  expect(stl.bytes.byteLength).toBe(84 + 50 * 12);
  const resin = await runExportPipeline(rig, snapshot({ printProfile: 'resin' }, { paint }));
  expect(resin.report.coloured).toBe(false);
  expect(readThreeMf(new Uint8Array(resin.bytes)).cornerColours).toBeNull();
});

test('a full-colour GLB carries the same colours as the 3MF', async () => {
  const { rig, paint } = paintedRig();
  const output = await runExportPipeline(rig, snapshot({ format: 'glb' }, { paint }));
  expect(output).toMatchObject({ extension: 'glb', mediaType: 'model/gltf-binary', report: { coloured: true } });
  const [primitive] = (await new WebIO().readBinary(new Uint8Array(output.bytes))).getRoot().listMeshes()[0].listPrimitives();
  const positions = primitive.getAttribute('POSITION')!.getArray()!;
  const colours = primitive.getAttribute('COLOR_0')!.getArray()!;
  for (let vertex = 0; vertex < positions.length / 3; vertex++) {
    expect(linearToHex(colours[vertex * 3], colours[vertex * 3 + 1], colours[vertex * 3 + 2])).toBe(positions[vertex * 3 + 1] > 0.04 ? '#ff0000' : '#808080');
  }
});

test('a rebuilt dog keeps its colours: every new vertex takes the colour of the surface it was rebuilt from', async () => {
  const tube = makeFoldedTube(0.1);
  const count = tube.positions.length / 3;
  const folded = { ...makeTestRig(), ...tube, joints: new Uint16Array(count * 4), weights: Float32Array.from({ length: count * 4 }, (_, i) => (i % 4 === 0 ? 1 : 0)), morphs: [] };
  // The tube is square, from x = 0 to x = side. Its x = side face is painted red; the x = 0 face stays grey, and
  // the four faces between blend from one to the other, as vertex colour does.
  const dense = new Uint8Array(count * 4);
  for (let vertex = 0; vertex < count; vertex++) if (tube.positions[vertex * 3] > 0) dense.set([255, 0, 0, 255], vertex * 4);
  const output = await runExportPipeline(folded, snapshot({}, { paint: packPaint(dense, tube.positions, REV) }), undefined, 200_000);
  expect(output.report).toMatchObject({ label: 'printable', coloured: true });
  expect(output.report.rebuiltVoxelMm).toBeGreaterThan(0);
  const read = readThreeMf(new Uint8Array(output.bytes));
  expect(read.indices.length / 3).toBe(output.report.triangleCount);
  const widthMm = read.positions.reduce((most, value, i) => (i % 3 === 0 ? Math.max(most, value) : most), 0);
  // How red a corner is: its red channel less its green one, 255 for the paint and 0 for the grey coat.
  const redness = (corner: number) => parseInt(read.cornerColours![corner].slice(1, 3), 16) - parseInt(read.cornerColours![corner].slice(3, 5), 16);
  const near = output.report.rebuiltVoxelMm! / 4;
  let [red, grey, between] = [0, 0, 0];
  read.indices.forEach((vertex, corner) => {
    const x = read.positions[vertex * 3];
    if (x > widthMm - near) { expect(redness(corner), `x ${x}`).toBeGreaterThan(200); red++; }
    else if (x < near) { expect(redness(corner), `x ${x}`).toBeLessThan(55); grey++; }
    else if (Math.abs(x - widthMm / 2) < near) { expect(redness(corner), `x ${x}`).toBeGreaterThan(55); expect(redness(corner), `x ${x}`).toBeLessThan(240); between++; }
  });
  expect(Math.min(red, grey, between)).toBeGreaterThan(100);
}, 60_000);
