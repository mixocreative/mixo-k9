#!/usr/bin/env node
// k9 package: turns a Blender export folder (detail.glb and whatever sits beside it) into an immutable breed
// package, <root>/<id>/<rev12>/, and points <root>/breeds.json at it (spec §08, ASSET-PIPELINE step 3).
// Usage: npm run package:breed -- <folder> --id <id> [--title <text>] [--variant-of <id>] [--licence <text>] [--root breeds]
// Every hash of a package is computed here and nowhere else (D-REV-1).
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { copyFileSync, existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { NodeIO } from '@gltf-transform/core';
import Ajv2020 from 'ajv/dist/2020.js';
import { BREEDS_BUDGET_MB, FIT_JOINT_TOL_M } from '../../src/engine/limits.ts';
import { checkCompatibleRevision, type RevisionFacts } from './checkCompatibleRevision.ts';
import { metresPerUnit, scaleDocumentLengths } from './glbUnits.ts';
import { hashTopology, type PrimitiveTopology } from './hashTopology.ts';

/** Share of the detail mesh's triangles the preview LOD aims for. A starting guess until Gate A measures a phone. */
const PREVIEW_TRIANGLE_RATIO = 0.25;
/** Files in the input folder that are read into the manifest, or rebuilt, instead of shipped. */
// Trap: the K9 panel writes export-settings.json and HOW-TO-USE.txt beside every detail.glb. They hold the
// export's time and this machine's paths: shipped, they would change a package's hash on every export.
const NOT_PAYLOAD = ['landmarks.json', 'breed.json', 'manifest.json', 'preview.glb', 'export-settings.json', 'HOW-TO-USE.txt'];

const SCHEMA_DIR = fileURLToPath(new URL('../../schemas/', import.meta.url));
const readJson = (file: string) => JSON.parse(readFileSync(file, 'utf8'));
const sha256 = (bytes: Uint8Array) => createHash('sha256').update(bytes).digest('hex');
const toJsonBytes = (value: unknown) => Buffer.from(`${JSON.stringify(value, null, 2)}\n`);
/** Every file under `dir`, as forward-slash paths relative to it, sorted so the manifest is the same on every machine. */
const listFilesIn = (dir: string) => readdirSync(dir, { recursive: true })
  .map((entry) => String(entry).replaceAll('\\', '/'))
  .filter((file) => statSync(path.join(dir, file)).isFile())
  .sort();

const ajv = new Ajv2020({ allErrors: true });
for (const file of readdirSync(SCHEMA_DIR)) ajv.addSchema(readJson(path.join(SCHEMA_DIR, file)), file);
/** Throws, naming every reason, if `value` does not fit schemas/<schemaFile>. */
function requireValid(schemaFile: string, value: unknown, what: string): void {
  const validate = ajv.getSchema(schemaFile)!;
  if (!validate(value)) throw new Error(`${what} does not fit ${schemaFile}: ${ajv.errorsText(validate.errors)}`);
}
/** The newest schemas/<kind>-<semver>.json, as its version: where rigVersion and lookVersion come from. */
function latestVocabularyVersion(kind: 'rig' | 'look'): string {
  const versions = readdirSync(SCHEMA_DIR).flatMap((file) => file.match(new RegExp(`^${kind}-(\\d+\\.\\d+\\.\\d+)\\.json$`))?.[1] ?? []);
  return versions.sort((a, b) => a.localeCompare(b, 'en', { numeric: true })).at(-1)!;
}

/** What the package needs to know about a GLB, read once so nothing else here touches glTF-Transform. */
interface GlbFacts {
  primitives: PrimitiveTopology[];
  triangleCount: number;
  boundsMin: number[];
  boundsMax: number[];
  joints: string[];
  shapeKeys: string[];
}

/**
 * Input: a GLB path. Output: its topology, rest bounds, joint names and morph target names. Reads the file only.
 * Trap: the bounds are the POSITION accessors' own min and max, in mesh space. That is the rest pose only
 * because a skinned mesh ignores its node transform and the Blender check refuses an unapplied scale.
 */
async function readGlbFacts(file: string): Promise<GlbFacts> {
  const root = (await new NodeIO().read(file)).getRoot();
  const facts: GlbFacts = { primitives: [], triangleCount: 0, boundsMin: [Infinity, Infinity, Infinity], boundsMax: [-Infinity, -Infinity, -Infinity], joints: [], shapeKeys: [] };
  for (const mesh of root.listMeshes()) {
    // Blender writes morph target names here; glTF itself has no other place for them.
    const targetNames = (mesh.getExtras().targetNames ?? []) as string[];
    for (const primitive of mesh.listPrimitives()) {
      const position = primitive.getAttribute('POSITION');
      const indices = primitive.getIndices()?.getArray();
      if (!position || !indices) throw new Error(`${file}: mesh "${mesh.getName()}" has a primitive with no positions or no index buffer`);
      if (primitive.listTargets().length !== targetNames.length) throw new Error(`${file}: mesh "${mesh.getName()}" has morph targets without names (extras.targetNames)`);
      facts.primitives.push({ vertexCount: position.getCount(), indices });
      facts.triangleCount += indices.length / 3;
      const min = position.getMin([]);
      const max = position.getMax([]);
      for (let axis = 0; axis < 3; axis++) {
        facts.boundsMin[axis] = Math.min(facts.boundsMin[axis], min[axis]);
        facts.boundsMax[axis] = Math.max(facts.boundsMax[axis], max[axis]);
      }
    }
    for (const name of targetNames) if (!facts.shapeKeys.includes(name)) facts.shapeKeys.push(name);
  }
  if (!facts.primitives.length) throw new Error(`${file}: no mesh`);
  facts.joints = [...new Set(root.listSkins().flatMap((skin) => skin.listJoints().map((joint) => joint.getName())))];
  return facts;
}

/**
 * Input: the detail GLB, its facts and where to write. Output: 'gltfpack' if the LOD was built and still has
 * every joint and shape key, else 'copy' (the detail GLB shipped as the preview). Writes `previewFile`.
 * Trap: -noq keeps positions as plain floats. Without it gltfpack quantises them and requires
 * KHR_mesh_quantization, which glTF-Transform core cannot read back, so the check below could not run.
 */
async function buildPreview(detailFile: string, detail: GlbFacts, previewFile: string): Promise<'gltfpack' | 'copy'> {
  const gltfpack = createRequire(import.meta.url).resolve('gltfpack/cli.js');
  const run = spawnSync(process.execPath, [gltfpack, '-i', detailFile, '-o', previewFile, '-noq', '-kn', '-km', '-ke', '-si', String(PREVIEW_TRIANGLE_RATIO)], { encoding: 'utf8' });
  const same = (a: string[], b: string[]) => a.length === b.length && a.every((name, i) => name === b[i]);
  let problem = run.status === 0 ? '' : `gltfpack failed: ${run.stderr || run.stdout}`;
  if (!problem) {
    const preview = await readGlbFacts(previewFile);
    if (!same(preview.joints, detail.joints)) problem = 'the LOD lost or reordered joints';
    else if (!same(preview.shapeKeys, detail.shapeKeys)) problem = 'the LOD lost shape keys';
  }
  if (!problem) return 'gltfpack';
  console.warn(`k9 package: ${problem}; shipping detail.glb as preview.glb instead`);
  copyFileSync(detailFile, previewFile);
  return 'copy';
}

/** Input: the folder's landmarks.json, or nothing. Output: its landmarks, each checked to lie inside the rest bounds. */
function readLandmarks(file: string, glb: GlbFacts): Record<string, number[]> | undefined {
  if (!existsSync(file)) return undefined;
  const landmarks = readJson(file) as Record<string, number[]>;
  for (const [id, at] of Object.entries(landmarks)) {
    const outside = !Array.isArray(at) || [0, 1, 2].some((axis) => !(at[axis] >= glb.boundsMin[axis] - FIT_JOINT_TOL_M && at[axis] <= glb.boundsMax[axis] + FIT_JOINT_TOL_M));
    // A landmark outside the mesh almost always means the two files disagree on units or on which axis is up.
    if (outside) throw new Error(`${file}: landmark "${id}" ${JSON.stringify(at)} is outside the rest bounds of detail.glb (${JSON.stringify(glb.boundsMin)} to ${JSON.stringify(glb.boundsMax)}, metres, Y up)`);
  }
  return landmarks;
}

export interface PackageOptions {
  /** The Blender export folder: detail.glb, optional textures, landmarks.json and breed.json. */
  inputDir: string;
  id: string;
  /** English name; defaults to the id. breed.json's `name` adds the other languages. */
  title?: string;
  variantOf?: string;
  licence?: string;
  /** The breeds root to write into; `breeds` in the repo, a temp folder to try a package out. */
  root: string;
}

export interface PackageResult {
  assetRevision: string;
  packageDir: string;
  preview: 'gltfpack' | 'copy';
  detailTriangles: number;
  previewTriangles: number;
  /** False for a test id (leading underscore): those are never listed in breeds.json. */
  indexed: boolean;
}

/**
 * Input: see PackageOptions. Output: the new revision and where it was written.
 * Side effects: writes <root>/<id>/<rev12>/ (never changes an existing one) and the id's entry in
 * <root>/breeds.json. Throws, having written nothing that stays, if the GLB is unusable, the manifest does not
 * fit its schema, the id is retired, the revision is not compatible with the live one, or the root would pass
 * BREEDS_BUDGET_MB.
 */
export async function packageBreed(options: PackageOptions): Promise<PackageResult> {
  const { inputDir, id, root } = options;
  const indexFile = path.join(root, 'breeds.json');
  const index = existsSync(indexFile) ? readJson(indexFile) : {};
  const listed = !id.startsWith('_');
  if (index[id]?.retired) throw new Error(`breed "${id}" is retired and frozen; release the change under a new id`);
  if (options.variantOf && !index[options.variantOf]) throw new Error(`--variant-of "${options.variantOf}" is not a breed in ${indexFile}`);

  const detailFile = path.join(inputDir, 'detail.glb');
  if (!existsSync(detailFile)) throw new Error(`${inputDir}: no detail.glb (export the breed from the K9 panel first)`);
  let glb = await readGlbFacts(detailFile);
  // Staged inside the root so the final rename never crosses drives. Trap: it counts against the budget while
  // it exists, so it is removed on every way out.
  const staging = path.join(root, id, '.staging');
  rmSync(staging, { recursive: true, force: true });
  mkdirSync(staging, { recursive: true });
  try {
    for (const file of listFilesIn(inputDir).filter((name) => !NOT_PAYLOAD.includes(name))) {
      mkdirSync(path.dirname(path.join(staging, file)), { recursive: true });
      copyFileSync(path.join(inputDir, file), path.join(staging, file));
    }
    // A millimetre export (dogs.blend is modelled in mm, D-UNITS-1) is shipped in metres, like every package.
    // Trap: the topology hash reads indices only, so a mm and a metre export of one dog are the same revision family.
    const stagedDetail = path.join(staging, 'detail.glb');
    const factor = metresPerUnit(glb.boundsMax[1] - glb.boundsMin[1]);
    if (factor !== 1) {
      const io = new NodeIO();
      const doc = await io.read(stagedDetail);
      scaleDocumentLengths(doc, factor);
      await io.write(stagedDetail, doc);
      glb = await readGlbFacts(stagedDetail);
    }
    const preview = await buildPreview(stagedDetail, glb, path.join(staging, 'preview.glb'));
    const previewTriangles = (await readGlbFacts(path.join(staging, 'preview.glb'))).triangleCount;

    // breed.json holds what only a person can say (traits, colours, fit controls, other-language names).
    // What the tool can measure always wins over it, so an authored number can never contradict the mesh.
    const authored = existsSync(path.join(inputDir, 'breed.json')) ? readJson(path.join(inputDir, 'breed.json')) : {};
    const regions = listFilesIn(inputDir).flatMap((file) => file.match(/^region-([a-z0-9-]+)\.[a-z0-9]+$/)?.[1] ?? []);
    const landmarks = readLandmarks(path.join(inputDir, 'landmarks.json'), glb);
    const rigVersion = latestVocabularyVersion('rig');
    const lookVersion = latestVocabularyVersion('look');
    const manifest = {
      ...authored,
      schemaVersion: (ajv.getSchema('manifest.schema.json')!.schema as { properties: { schemaVersion: { const: string } } }).properties.schemaVersion.const,
      rigVersion,
      lookVersion,
      id,
      ...(options.variantOf ? { variantOf: options.variantOf } : {}),
      name: { ...authored.name, en: options.title ?? authored.name?.en ?? id },
      units: 'm',
      restBoundsM: glb.boundsMax.map((max, axis) => max - glb.boundsMin[axis]),
      ...(landmarks ? { landmarks } : {}),
      // The K9 panel names bones by their rig id, so the map from rig id to node name is the identity.
      boneMap: Object.fromEntries(glb.joints.map((name) => [name, name])),
      boneCount: glb.joints.length,
      shapeKeys: glb.shapeKeys,
      ...(regions.length || !authored.regions ? { regions } : {}),
      topologyRevision: hashTopology(glb.primitives),
      files: listFilesIn(staging).map((file) => {
        const bytes = readFileSync(path.join(staging, file));
        return { path: file, sha256: sha256(bytes), bytes: bytes.length };
      }),
      licence: options.licence ?? authored.licence ?? 'All rights reserved',
    };
    requireValid('manifest.schema.json', manifest, 'the manifest');

    const live: string | undefined = listed ? index[id]?.live : undefined;
    const manifestBytes = toJsonBytes(manifest);
    const assetRevision = sha256(manifestBytes);
    if (live && live !== assetRevision) {
      const liveManifest = readJson(path.join(root, id, live.slice(0, 12), 'manifest.json')) as RevisionFacts;
      const reasons = checkCompatibleRevision(liveManifest, manifest);
      if (reasons.length) throw new Error(`not a compatible revision of "${id}" (spec §08); release it under a new id:\n  ${reasons.join('\n  ')}`);
    }

    writeFileSync(path.join(staging, 'manifest.json'), manifestBytes);
    const rootMb = listFilesIn(root).reduce((sum, file) => sum + statSync(path.join(root, file)).size, 0) / (1024 * 1024);
    if (rootMb > BREEDS_BUDGET_MB) throw new Error(`${root} would be ${rootMb.toFixed(1)} MB, over the ${BREEDS_BUDGET_MB} MB budget (BREEDS_BUDGET_MB)`);
    const packageDir = path.join(root, id, assetRevision.slice(0, 12));
    // Same hash means same bytes: an existing package is left exactly as it is.
    if (!existsSync(packageDir)) renameSync(staging, packageDir);

    if (listed && live !== assetRevision) {
      // A fresh entry on purpose: approvedBy and approvedOn described the old live revision, not this one.
      index[id] = {
        title: manifest.name.en,
        live: assetRevision,
        ...(live ? { previous: live } : {}),
        rigVersion,
        lookVersion,
        retired: false,
        ...(options.variantOf ? { variantOf: options.variantOf } : {}),
      };
      const sorted = Object.fromEntries(Object.entries(index).sort(([a], [b]) => a.localeCompare(b, 'en')));
      requireValid('breeds-index.schema.json', sorted, indexFile);
      writeFileSync(indexFile, toJsonBytes(sorted));
    }
    return { assetRevision, packageDir, preview, detailTriangles: glb.triangleCount, previewTriangles, indexed: listed };
  } finally {
    rmSync(staging, { recursive: true, force: true });
  }
}

if (import.meta.main) {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: { id: { type: 'string' }, title: { type: 'string' }, 'variant-of': { type: 'string' }, licence: { type: 'string' }, root: { type: 'string', default: 'breeds' } },
  });
  if (positionals.length !== 1 || !values.id) {
    console.error('usage: npm run package:breed -- <folder with detail.glb> --id <id> [--title <text>] [--variant-of <id>] [--licence <text>] [--root breeds]');
    process.exit(2);
  }
  try {
    const result = await packageBreed({ inputDir: positionals[0], id: values.id, title: values.title, variantOf: values['variant-of'], licence: values.licence, root: values.root });
    console.log(`k9 package: ${result.packageDir.replaceAll('\\', '/')}`);
    console.log(`  assetRevision ${result.assetRevision}`);
    console.log(`  preview: ${result.preview}, ${result.previewTriangles} of ${result.detailTriangles} triangles`);
    console.log(result.indexed ? `  ${values.root}/breeds.json: "${values.id}" is live on this revision` : '  test id (leading underscore): not listed in breeds.json');
  } catch (error) {
    console.error(`k9 package: ${(error as Error).message}`);
    process.exit(1);
  }
}
