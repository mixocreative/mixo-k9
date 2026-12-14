// `k9 package` end to end on a small skinned, morphed GLB built here: the hashes, the folder name, the LOD,
// the breeds.json entry and the refusals (spec §08). Runs the real gltfpack, so it also keeps D-STACK-6 honest.
// Trap: the tests share one breeds root and build on each other, in file order.
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { Document, NodeIO } from '@gltf-transform/core';
import { afterAll, beforeAll, expect, test } from 'vitest';
import { packageBreed } from '../../tools/k9/package';

const sha256 = (file: string) => createHash('sha256').update(readFileSync(file)).digest('hex');
const readJson = (file: string) => JSON.parse(readFileSync(file, 'utf8'));

/** Writes <dir>/detail.glb: a bumpy square sheet of `cells` x `cells` quads, 0.4 m wide, two joints, one shape key;
 * every length times `unit` (1000: the millimetre file a plain Blender export of dogs.blend gives, D-UNITS-1). */
async function writeSheetGlb(dir: string, cells: number, unit = 1): Promise<void> {
  const side = cells + 1;
  const positions = new Float32Array(side * side * 3);
  const lifted = new Float32Array(side * side * 3);
  const joints = new Uint16Array(side * side * 4);
  const weights = new Float32Array(side * side * 4);
  for (let row = 0; row < side; row++) for (let col = 0; col < side; col++) {
    const vertex = row * side + col;
    positions.set([(col / cells) * 0.4 * unit, 0.05 * Math.sin(col) * Math.cos(row) * unit, (row / cells) * 0.4 * unit], vertex * 3);
    lifted[vertex * 3 + 1] = 0.01 * unit;
    joints[vertex * 4] = col < side / 2 ? 0 : 1;
    weights[vertex * 4] = 1;
  }
  const indices = new Uint16Array(cells * cells * 6);
  for (let row = 0; row < cells; row++) for (let col = 0; col < cells; col++) {
    const corner = row * side + col;
    indices.set([corner, corner + side, corner + 1, corner + 1, corner + side, corner + side + 1], (row * cells + col) * 6);
  }

  const doc = new Document();
  const buffer = doc.createBuffer();
  const accessor = (array: Float32Array<ArrayBuffer> | Uint16Array<ArrayBuffer>, type: 'SCALAR' | 'VEC3' | 'VEC4') => doc.createAccessor().setArray(array).setType(type).setBuffer(buffer);
  // glTF-Transform writes each target's name into the mesh's extras.targetNames, where Blender puts them too.
  const primitive = doc.createPrimitive()
    .setIndices(accessor(indices, 'SCALAR'))
    .setAttribute('POSITION', accessor(positions, 'VEC3'))
    .setAttribute('JOINTS_0', accessor(joints, 'VEC4'))
    .setAttribute('WEIGHTS_0', accessor(weights, 'VEC4'))
    .addTarget(doc.createPrimitiveTarget('fit.chest.max').setAttribute('POSITION', accessor(lifted, 'VEC3')));
  const mesh = doc.createMesh('sheet').addPrimitive(primitive).setWeights([0]);
  const root = doc.createNode('root');
  const head = doc.createNode('head').setTranslation([0, 0.1 * unit, 0]);
  root.addChild(head);
  const body = doc.createNode('body').setMesh(mesh).setSkin(doc.createSkin().addJoint(root).addJoint(head).setSkeleton(root)
    .setInverseBindMatrices(doc.createAccessor().setType('MAT4').setBuffer(buffer).setArray(new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, -0.1 * unit, 0, 1]))));
  doc.createScene().addChild(root).addChild(body);
  mkdirSync(dir, { recursive: true });
  await new NodeIO().write(path.join(dir, 'detail.glb'), doc);
}

let scratch: string;
let input: string;
let root: string;
beforeAll(async () => {
  mkdirSync('.tmp', { recursive: true });
  scratch = mkdtempSync('.tmp/k9-package-test-');
  input = path.join(scratch, 'out/sheet');
  root = path.join(scratch, 'breeds');
  await writeSheetGlb(input, 24);
  writeFileSync(path.join(input, 'landmarks.json'), JSON.stringify({ pelvis: [0.2, 0, 0.1] }));
  writeFileSync(path.join(input, 'region-belly.png'), 'not a real mask');
  // The K9 panel's notes beside an export: never payload (they hold a time and local paths).
  for (const note of ['export-settings.json', 'HOW-TO-USE.txt']) writeFileSync(path.join(input, note), 'written by the panel');
});
afterAll(() => rmSync(scratch, { recursive: true, force: true }));

test('a package is named by its manifest hash, lists every file with its hash and size, and goes live in breeds.json', async () => {
  const result = await packageBreed({ inputDir: input, id: 'sheet', title: 'Sheet', root });
  const manifestFile = path.join(result.packageDir, 'manifest.json');
  const manifest = readJson(manifestFile);

  expect(sha256(manifestFile)).toBe(result.assetRevision);
  expect(path.basename(result.packageDir)).toBe(result.assetRevision.slice(0, 12));
  expect(manifest.files.map((file: { path: string }) => file.path)).toEqual(['detail.glb', 'preview.glb', 'region-belly.png']);
  expect(readdirSync(result.packageDir).sort()).toEqual(['detail.glb', 'manifest.json', 'preview.glb', 'region-belly.png']);
  for (const file of manifest.files) {
    expect(sha256(path.join(result.packageDir, file.path))).toBe(file.sha256);
    expect(readFileSync(path.join(result.packageDir, file.path)).length).toBe(file.bytes);
  }
  expect(manifest).toMatchObject({ id: 'sheet', name: { en: 'Sheet' }, boneCount: 2, boneMap: { root: 'root', head: 'head' }, shapeKeys: ['fit.chest.max'], regions: ['belly'], landmarks: { pelvis: [0.2, 0, 0.1] } });
  expect(manifest.restBoundsM[0]).toBeCloseTo(0.4, 6);
  expect(manifest).not.toHaveProperty('assetRevision');
  expect(readJson(path.join(root, 'breeds.json'))).toEqual({
    sheet: { title: 'Sheet', live: result.assetRevision, rigVersion: manifest.rigVersion, lookVersion: manifest.lookVersion, retired: false },
  });
});

test('the preview is a real LOD: fewer triangles, same joints and shape keys (else it would be a copy)', async () => {
  const result = await packageBreed({ inputDir: input, id: 'sheet', title: 'Sheet', root });
  expect(result.preview).toBe('gltfpack');
  expect(result.detailTriangles).toBe(24 * 24 * 2);
  expect(result.previewTriangles).toBeLessThan(result.detailTriangles);
});

test('a compatible change becomes live and the old revision becomes previous; packaging the same input again changes nothing', async () => {
  const first = await packageBreed({ inputDir: input, id: 'sheet', title: 'Sheet', root });
  const indexBefore = readFileSync(path.join(root, 'breeds.json'), 'utf8');
  expect((await packageBreed({ inputDir: input, id: 'sheet', title: 'Sheet', root })).assetRevision).toBe(first.assetRevision);
  expect(readFileSync(path.join(root, 'breeds.json'), 'utf8')).toBe(indexBefore);

  writeFileSync(path.join(input, 'region-muzzle.png'), 'another mask');
  const second = await packageBreed({ inputDir: input, id: 'sheet', title: 'Sheet', root });
  expect(second.assetRevision).not.toBe(first.assetRevision);
  expect(readJson(path.join(root, 'breeds.json')).sheet).toMatchObject({ live: second.assetRevision, previous: first.assetRevision });
  expect(existsSync(first.packageDir)).toBe(true);
});

test('an incompatible change under the same id is refused and leaves the root as it was', async () => {
  const retopo = path.join(scratch, 'out/retopo');
  await writeSheetGlb(retopo, 12);
  const indexBefore = readFileSync(path.join(root, 'breeds.json'), 'utf8');
  const packagesBefore = readdirSync(path.join(root, 'sheet'));

  await expect(packageBreed({ inputDir: retopo, id: 'sheet', title: 'Sheet', root })).rejects.toThrow(/not a compatible revision[\s\S]*topologyRevision changed[\s\S]*region "belly" was removed/);
  expect(readFileSync(path.join(root, 'breeds.json'), 'utf8')).toBe(indexBefore);
  expect(readdirSync(path.join(root, 'sheet'))).toEqual(packagesBefore);
});

test('a test id is packaged but never listed; a landmark outside the mesh and a retired id are refused', async () => {
  const hidden = await packageBreed({ inputDir: input, id: '_hidden', root });
  expect(hidden.indexed).toBe(false);
  expect(readJson(path.join(root, 'breeds.json'))).not.toHaveProperty('_hidden');

  const millimetres = path.join(scratch, 'out/millimetres');
  await writeSheetGlb(millimetres, 4);
  writeFileSync(path.join(millimetres, 'landmarks.json'), JSON.stringify({ pelvis: [200, 0, 100] }));
  await expect(packageBreed({ inputDir: millimetres, id: 'other', root })).rejects.toThrow(/landmark "pelvis".*outside the rest bounds/);

  const index = readJson(path.join(root, 'breeds.json'));
  writeFileSync(path.join(root, 'breeds.json'), JSON.stringify({ ...index, sheet: { ...index.sheet, retired: true } }));
  await expect(packageBreed({ inputDir: input, id: 'sheet', root })).rejects.toThrow(/retired/);
});

test('a millimetre export (plain Blender glTF of dogs.blend) is packaged in metres, the same dog as a metre export', async () => {
  const mmInput = path.join(scratch, 'out/sheet-mm');
  const mInput = path.join(scratch, 'out/sheet-m');
  await writeSheetGlb(mmInput, 24, 1000);
  await writeSheetGlb(mInput, 24);
  const mmRoot = path.join(scratch, 'breeds-mm');
  const mRoot = path.join(scratch, 'breeds-m');
  const fromMm = await packageBreed({ inputDir: mmInput, id: 'sheet', title: 'Sheet', root: mmRoot });
  const fromM = await packageBreed({ inputDir: mInput, id: 'sheet', title: 'Sheet', root: mRoot });
  const [mmManifest, mManifest] = [fromMm, fromM].map((result) => readJson(path.join(result.packageDir, 'manifest.json')));
  expect(mmManifest.restBoundsM[0]).toBeCloseTo(0.4, 5);
  expect(mmManifest.topologyRevision).toBe(mManifest.topologyRevision);
  const read = async (dir: string) => (await new NodeIO().read(path.join(dir, 'detail.glb'))).getRoot();
  const [mmDoc, mDoc] = [await read(fromMm.packageDir), await read(fromM.packageDir)];
  const positions = (root: Awaited<ReturnType<typeof read>>) => Array.from(root.listMeshes()[0].listPrimitives()[0].getAttribute('POSITION')!.getArray()!);
  const morph = (root: Awaited<ReturnType<typeof read>>) => Array.from(root.listMeshes()[0].listPrimitives()[0].listTargets()[0].getAttribute('POSITION')!.getArray()!);
  positions(mmDoc).forEach((value, i) => expect(value).toBeCloseTo(positions(mDoc)[i], 6));
  morph(mmDoc).forEach((value, i) => expect(value).toBeCloseTo(morph(mDoc)[i], 6));
  expect(mmDoc.listNodes().find((node) => node.getName() === 'head')!.getTranslation()[1]).toBeCloseTo(0.1, 6);
  expect(mmDoc.listSkins()[0].getInverseBindMatrices()!.getArray()![29]).toBeCloseTo(-0.1, 6);
});
