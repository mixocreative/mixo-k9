// Every released breed against the engine (T14, R17): its meshes read, the evaluator reproduces the authored
// rest, the default dog exports Printable (R23), and every catalogue pose the breed can take evaluates to a
// closed, finite, one-piece surface. A new breed or pose can fail only its own row.
// Not checked here: that a POSED dog exports Printable. A folded pose passes through itself and is rebuilt as
// one solid (DECISIONS D-SELF-2), which takes seconds a row: tests/slow/pose-export.slow.ts, `npm run test:slow`.
import { readFileSync } from 'node:fs';
import { describe, expect, test } from 'vitest';
import { readBreedMesh } from '../../src/assets/readBreedMesh';
import { listForBreed, loadCatalogue, type IndexEntry } from '../../src/catalogue/loadCatalogue';
import { evaluateStencilLayer, makeStencilMesh, type Stencil } from '../../src/engine/colour/stencil';
import { evaluateGeometry } from '../../src/engine/evaluateGeometry';
import { listFitControls, resolveMorphWeights } from '../../src/engine/fit/applyFit';
import { runExportPipeline } from '../../src/engine/export/runExportPipeline';
import { validateGeometry } from '../../src/engine/export/validateGeometry';
import { countAllowedShells } from '../../src/engine/export/allowedShells';
import { boundsTolMm, DEFAULT_TARGET_HEIGHT_MM, GOLDEN_DRIFT_TOL_M, SOCKET_TAG } from '../../src/engine/limits';
import { cutOwnSkin, findOwnSkin } from '../../src/engine/parts/cutOwnSkin';
import type { PoseDocument } from '../../src/engine/pose/composePose';
import { multiplyMatrices, writeTrsMatrix } from '../../src/engine/math3d';
import { resolveDogState } from '../../src/engine/resolveDogState';

const readJson = (file: string) => JSON.parse(readFileSync(file, 'utf8'));
const readGlb = (file: string) => {
  const bytes = readFileSync(file);
  return readBreedMesh(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer);
};
// K9_CATALOGUE_ROOT: a test catalogue in place of catalogue/ (base v2's parts: `.tmp/dogbuild/v2/catalogue`).
const CATALOGUE = process.env.K9_CATALOGUE_ROOT ?? 'catalogue';
const catalogue = loadCatalogue(readJson(`${CATALOGUE}/index.json`).items as IndexEntry[], (path) => readJson(`${CATALOGUE}/${path}`));
// K9_BREEDS_ROOT: a test package outside the shipped catalogue (base v2: `.tmp/dogbuild/v2/breeds`).
const ROOT = process.env.K9_BREEDS_ROOT ?? 'breeds';
const breeds = Object.entries(readJson(`${ROOT}/breeds.json`) as Record<string, { live: string }>);

test('breeds.json lists at least one breed', () => {
  expect(breeds.length).toBeGreaterThan(0);
});

describe.each(breeds)('%s', (id, entry) => {
  const dir = `${ROOT}/${id}/${entry.live.slice(0, 12)}`;
  const manifest = readJson(`${dir}/manifest.json`);
  const poses = listForBreed(catalogue, manifest).filter((item) => item.kind === 'pose');

  test('preview and detail carry the same bones and the shape keys the manifest lists', async () => {
    const [preview, detail] = [await readGlb(`${dir}/preview.glb`), await readGlb(`${dir}/detail.glb`)];
    expect(preview.skeleton.names).toEqual(detail.skeleton.names);
    expect(detail.morphs.map((morph) => morph.name)).toEqual(manifest.shapeKeys ?? []);
    expect(preview.morphs.map((morph) => morph.name)).toEqual(manifest.shapeKeys ?? []);
    expect(preview.positions.length).toBeLessThan(detail.positions.length);
  });

  test('the evaluator reproduces the authored rest of both meshes', async () => {
    for (const file of ['preview.glb', 'detail.glb']) {
      const mesh = await readGlb(`${dir}/${file}`);
      const { positions, liftM } = resolveDogState(mesh, mesh.morphs.map(() => 0), null);
      const worst = positions.reduce((most, value, i) => Math.max(most, Math.abs(value - mesh.positions[i])), 0);
      // Float32 joint matrices carry about a micrometre of noise on a metre-long dog; the evaluator's own
      // drift tolerance is the bound, not the tighter Babylon parity one.
      expect(worst, file).toBeLessThan(GOLDEN_DRIFT_TOL_M);
      expect(Math.abs(liftM), file).toBeLessThan(GOLDEN_DRIFT_TOL_M);
    }
  });

  // Fit moves the joints (DECISIONS D-FIT-JOINTS). Two things that would break with a rig the rule misreads
  // (a scaled bone, a node between two joints): the fit must not move a resting vertex twice, and the viewport,
  // which skins with the GLB's own inverse binds from the bone places it is handed, must draw the engine's dog.
  test('a fitted dog: its rest is the morphs alone, and the viewport\'s bones skin a pose as the engine does (R17)', async () => {
    const mesh = await readGlb(`${dir}/preview.glb`);
    const names = mesh.morphs.map((morph) => morph.name);
    const weights = resolveMorphWeights(names, Object.fromEntries(listFitControls(names).map((control) => [control.id, -1])));
    const rest = resolveDogState(mesh, weights, null);
    const morphed = Float32Array.from(mesh.positions);
    mesh.morphs.forEach((morph, i) => { if (weights[i]) morph.deltas.forEach((delta, at) => { morphed[at] += delta * weights[i]; }); });
    const drift = rest.positions.reduce((most, value, at) => Math.max(most, Math.abs(value - morphed[at] - (at % 3 === 1 ? rest.liftM : 0))), 0);
    expect(drift).toBeLessThan(GOLDEN_DRIFT_TOL_M);

    const state = resolveDogState(mesh, weights, (poses.find((item) => item.id === 'lie') ?? poses[0]).pose as PoseDocument);
    const { skeleton } = mesh;
    const [world, local, skin] = [new Float32Array(skeleton.names.length * 16), new Float32Array(16), new Float32Array(skeleton.names.length * 16)];
    for (const joint of skeleton.order) {
      const turn = Array.from(state.localRotations.subarray(joint * 4, joint * 4 + 4)) as [number, number, number, number];
      writeTrsMatrix(local, 0, state.localTranslations, joint * 3, turn, skeleton.restS, joint * 3);
      if (skeleton.parents[joint] < 0) multiplyMatrices(world, joint * 16, skeleton.parentMatrix, 0, local, 0);
      else multiplyMatrices(world, joint * 16, world, skeleton.parents[joint] * 16, local, 0);
      multiplyMatrices(skin, joint * 16, world, joint * 16, skeleton.inverseBinds, joint * 16);
    }
    const drawn = evaluateGeometry(mesh, { morphWeights: weights, skinMatrices: skin, liftM: state.liftM });
    expect(drawn.reduce((most, value, at) => Math.max(most, Math.abs(value - state.positions[at])), 0)).toBeLessThan(GOLDEN_DRIFT_TOL_M);
    // And it is a different dog from the one bent about the default joints: the rule is on.
    expect(state.skeleton).not.toBe(skeleton);
  });

  test('the default dog exports Printable at the default size (R23)', async () => {
    const mesh = await readGlb(`${dir}/detail.glb`);
    const { report } = await runExportPipeline(mesh, {
      appVersion: '0.0.0',
      breed: { id, assetRevision: entry.live, topologyRevision: manifest.topologyRevision },
      fit: {},
      morphWeights: {},
      pose: null,
      colour: { baseHex: null, lightness: 0, lighterBelly: true, pattern: null, paint: null },
      export: { printProfile: 'resin', format: 'stl', size: { kind: 'target', dimension: 'height', mm: DEFAULT_TARGET_HEIGHT_MM } },
    });
    expect(report.failing).toEqual([]);
    expect(report.label).toBe('printable');
    expect(Math.abs(report.sizeMm[1] - DEFAULT_TARGET_HEIGHT_MM)).toBeLessThanOrEqual(boundsTolMm(DEFAULT_TARGET_HEIGHT_MM));
  }, 60_000); // a dog with shells (eyeballs, tongue: allowedShells.ts) is always rebuilt, about 10 s

  test('the catalogue offers this breed at least the four launch body poses', () => {
    expect(poses.length).toBeGreaterThanOrEqual(4);
  });

  test.each(poses.map((item) => [item.id, item] as const))('pose %s: a closed, finite, one-piece surface resting on the floor', async (_, item) => {
    const mesh = await readGlb(`${dir}/preview.glb`);
    const weights = resolveMorphWeights(mesh.morphs.map((morph) => morph.name), {});
    const state = resolveDogState(mesh, weights, item.pose as PoseDocument);
    // One body, plus the shells the allowlist names with its reasons (eyeballs, tongue on base v2: D-BASE-2).
    const report = validateGeometry({ positions: state.positions, indices: mesh.indices }, 1 + countAllowedShells(mesh));
    expect(report.nonFiniteCoords).toBe(0);
    expect(report.boundaryEdges).toBe(0);
    expect(report.partCount).toBe(report.intendedParts);
    expect(report.signedVolume).toBeGreaterThan(0);
    // Paws (or whatever is lowest) on the floor the rest dog stood on.
    expect(report.bounds.min[1]).toBeCloseTo(Math.min(...mesh.positions.filter((_, i) => i % 3 === 1)), 5);
    // And on its body: a tail that hangs at rest is laid on the floor, not stood on (pose/layTailOnFloor.ts).
    // Before that a sitting German Shepherd was 16 % of its height in the air, on its tail tip.
    const tailBones = mesh.skeleton.names.flatMap((name, joint) => (name.startsWith('tail.') ? [joint] : []));
    const isTail = findOwnSkin(mesh, tailBones);
    const bodyLowest = Math.min(...Array.from(isTail, (own, vertex) => (own ? Infinity : state.positions[vertex * 3 + 1])));
    expect((bodyLowest - report.bounds.min[1]) / (report.bounds.max[1] - report.bounds.min[1])).toBeLessThan(0.01);
  });

  // A breed's ears and tail are tagged on its mesh (DECISIONS D-MODEL-1, make_dog.tag_own_parts), and the cut that
  // swaps a part reads the chain's SKIN, not the tag (the preview mesh has no tags). So the two must say the same
  // thing, or choosing another ear would take off a cheek and leave the ear. A package without tags is not checked.
  // A socket base (D-PARTS-3, base v2) has no ear or tail: its chain holds no skin and the tag is the socket patch,
  // which must leave exactly one ring when cut, the ring a part seats on.
  test.each([['region_tail_own', /^tail\./], ['region_ear_own_l', /^ear\..*\.L$/], ['region_ear_own_r', /^ear\..*\.R$/]] as const)('own part %s: the skin its chain holds is the skin the breed tagged', async (region, bone) => {
    const mesh = await readGlb(`${dir}/detail.glb`);
    const tagged = mesh.regions?.[region];
    if (!tagged || !tagged.some((value) => value > 0.5)) return;
    const held = findOwnSkin(mesh, mesh.skeleton.names.flatMap((name, joint) => (bone.test(name) ? [joint] : [])));
    if (!held.some((flag) => flag)) {
      expect(cutOwnSkin(mesh.indices, Uint8Array.from(tagged, (value) => (value >= SOCKET_TAG ? 1 : 0))).loops).toHaveLength(1);
      return;
    }
    let [both, either] = [0, 0];
    tagged.forEach((value, vertex) => {
      if (value > 0.5 && held[vertex]) both++;
      if (value > 0.5 || held[vertex]) either++;
    });
    expect(both / either, `${both} of ${either} vertices agree`).toBeGreaterThan(0.8);
  });

  // The coat patterns and coats this breed is offered (DECISIONS D-COLOUR-1): each is data alone, so this row is
  // all that stands between a pattern whose masks miss the dog (or drown it) and the Colour step.
  const patterns = listForBreed(catalogue, manifest).filter((item) => item.kind === 'pattern');
  test('the catalogue offers this breed the launch patterns, and every coat that brings a pattern names one of them', () => {
    expect(patterns.length).toBeGreaterThanOrEqual(12);
    const refs = patterns.map((item) => `${item.id}@${item.version}`);
    for (const coat of listForBreed(catalogue, manifest).filter((item) => item.kind === 'colour' && item.pattern)) {
      expect(refs, coat.id).toContain(coat.pattern);
      const slots = (patterns[refs.indexOf(coat.pattern as string)].params as Stencil).slots.map((slot) => slot.id);
      for (const slot of Object.keys(coat.slots as object)) expect(slots, `${coat.id} colours slot ${slot}`).toContain(slot);
    }
  });

  test.each(patterns.map((item) => [item.id, item] as const))('pattern %s: every layer marks part of the dog, not none of it and not all', async (_, item) => {
    const stencilMesh = makeStencilMesh(await readGlb(`${dir}/detail.glb`));
    const stencil = item.params as Stencil;
    for (const [n, layer] of stencil.layers.entries()) {
      expect(stencil.slots.map((slot) => slot.id), `layer ${n}`).toContain(layer.slot);
      const cover = evaluateStencilLayer(layer, stencilMesh, 1);
      const share = cover.reduce((sum, value) => sum + value, 0) / cover.length;
      expect(cover.every((value) => value >= 0 && value <= 1), `layer ${n}`).toBe(true);
      expect(share, `layer ${n} covers ${(share * 100).toFixed(2)} % of the dog`).toBeGreaterThan(0.001);
      expect(share, `layer ${n} covers ${(share * 100).toFixed(2)} % of the dog`).toBeLessThan(0.9);
    }
  });
});
