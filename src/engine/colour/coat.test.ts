// The coat's pure parts: the stencil maths of a pattern, the brush, the paint layer and its saved form, the ray
// that finds where the pointer hit, and the order the layers compose in.
import { expect, test } from 'vitest';
import { validateSchema } from '../../assets/validateSchema';
import { PAINT_TRANSFER_REACH_M } from '../limits';
import { makeTestRig } from '../testRig';
import { applyDab, beginStroke, buildAdjacency, cancelStroke, collectDab, hasStrokeChanged } from './brush';
import { castRay } from './castRay';
import { composeCoat, type Coat } from './composeCoat';
import { hexToLinear, linearToHex, linearToSrgb8 } from './mixCoatColour';
import { fractalNoise } from './noise';
import { decodePaint, encodePaint, packPaint, unpackPaint } from './paintLayer';
import { buildPointGrid, findNearest } from './pointGrid';
import { evaluateStencilLayer, makeStencilMesh, type Mask } from './stencil';

// A flat sheet in the x-y plane, `side` vertices each way, `step` apart, two triangles a square, facing +z.
function makeSheet(side: number, step: number, z = 0) {
  const positions = Float32Array.from({ length: side * side * 3 }, (_, i) => [(Math.floor(i / 3) % side) * step, Math.floor(i / 3 / side) * step, z][i % 3]);
  const indices: number[] = [];
  for (let row = 0; row < side - 1; row++) {
    for (let col = 0; col < side - 1; col++) {
      const a = row * side + col;
      indices.push(a, a + 1, a + side, a + 1, a + side + 1, a + side);
    }
  }
  return { positions, indices: Uint32Array.from(indices) };
}

// ---- stencil ----

const rig = makeTestRig(); // a box 0.2 × 1 × 0.2 m; vertices above y 0.5 follow `knee`, the rest `hip`
const rigMesh = makeStencilMesh(rig);
const cover = (mask: Mask, seed = 1) => Array.from(evaluateStencilLayer({ slot: 's', mask }, rigMesh, seed));
const isTop = Array.from({ length: 8 }, (_, vertex) => rig.positions[vertex * 3 + 1] > 0.5);

test('a bone origin is read back from its inverse bind', () => {
  expect(Array.from(rigMesh.boneOrigins, (value) => value + 0)).toEqual([0, 0, 0, 0, 0.5, 0]); // + 0: −0 is 0 here
});

test('a bones mask covers the vertices skinned to those bones; a trailing * matches any ending', () => {
  expect(cover({ bones: ['knee'] })).toEqual(isTop.map(Number));
  expect(cover({ bones: ['kn*'] })).toEqual(isTop.map(Number));
  expect(cover({ bones: ['nobody'] })).toEqual(isTop.map(() => 0));
});

test('a region mask covers what the breed\'s author painted; a mesh without the region gets nothing', () => {
  const painted = makeStencilMesh({ ...rig, regions: { region_mark_blaze: Float32Array.from(isTop.map(Number)) } });
  expect(Array.from(evaluateStencilLayer({ slot: 's', mask: { region: 'region_mark_blaze' } }, painted, 1))).toEqual(isTop.map(Number));
  expect(cover({ region: 'region_mark_blaze' })).toEqual(isTop.map(() => 0));
});

test('an axis mask ramps across the body box, either way round', () => {
  expect(cover({ axis: 'y', from: 0.4, to: 0.6 })).toEqual(isTop.map(Number));
  expect(cover({ axis: 'y', from: 0.6, to: 0.4 })).toEqual(isTop.map((top) => Number(!top)));
  // Every vertex of the box is at its widest point.
  expect(cover({ axis: 'side', from: 0.5, to: 0.9 })).toEqual(isTop.map(() => 1));
  // Half way up a ramp is half covered (smoothstep passes through the middle).
  expect(evaluateStencilLayer({ slot: 's', mask: { axis: 'y', from: -1, to: 1 } }, rigMesh, 1)[0]).toBeCloseTo(0.5, 6);
});

test('a near mask is a soft ball on the skin nearest a bone, mirrored with `both`', () => {
  // The knee is at (0, 0.5, 0), 0.52 m from every corner. Radius and offset are in body heights (1 m here).
  // The ball's middle is the nearest vertex, so even a ball far smaller than that distance marks the dog:
  // a place tuned on one breed still lands on the next (the white chest that missed four breeds, 2026-12-14).
  const small = cover({ near: 'knee', radius: 0.4 });
  expect(Math.max(...small)).toBe(1);
  expect(small).toContain(0);
  expect(cover({ near: 'knee', radius: 2, soft: 0 })).toEqual(isTop.map(() => 1));
  const oneSide = cover({ near: 'knee', offset: [0.1, 0.5, 0.1], radius: 0.05 });
  expect(oneSide.filter((value) => value === 1)).toHaveLength(1);
  expect(cover({ near: 'knee', offset: [0.1, 0.5, 0.1], radius: 0.05, both: true }).filter((value) => value === 1)).toHaveLength(2);
  expect(cover({ near: 'no-such-bone', radius: 5 })).toEqual(isTop.map(() => 0));
});

test('all multiplies, any takes the most, not inverts', () => {
  const top: Mask = { bones: ['knee'] };
  expect(cover({ all: [top, { not: top }] })).toEqual(isTop.map(() => 0));
  expect(cover({ any: [top, { not: top }] })).toEqual(isTop.map(() => 1));
});

test('noise is the same for the same seed and place, differs with the seed, and stays in 0…1', () => {
  const samples = Array.from({ length: 200 }, (_, i) => fractalNoise(i * 0.37, i * 0.11, i * 0.73, 5, 3));
  expect(samples).toEqual(Array.from({ length: 200 }, (_, i) => fractalNoise(i * 0.37, i * 0.11, i * 0.73, 5, 3)));
  expect(samples).not.toEqual(Array.from({ length: 200 }, (_, i) => fractalNoise(i * 0.37, i * 0.11, i * 0.73, 6, 3)));
  expect(Math.min(...samples)).toBeGreaterThanOrEqual(0);
  expect(Math.max(...samples)).toBeLessThanOrEqual(1);
  // Not a constant: a pattern of one value would be no pattern.
  expect(Math.max(...samples) - Math.min(...samples)).toBeGreaterThan(0.3);
  const mask: Mask = { noise: { scale: 3, from: 0.4, to: 0.6 } };
  expect(cover(mask, 7)).toEqual(cover(mask, 7));
});

test('a layer\'s opacity caps its coverage, and a warp keeps a mirrored mask mirrored', () => {
  expect(Array.from(evaluateStencilLayer({ slot: 's', mask: { bones: ['knee'] }, opacity: 0.5 }, rigMesh, 1))).toEqual(isTop.map((top) => (top ? 0.5 : 0)));
  const warped = evaluateStencilLayer({ slot: 's', mask: { axis: 'y', from: 0.3, to: 0.7 }, warp: { amount: 0.2, scale: 3 } }, rigMesh, 3);
  for (let vertex = 0; vertex < 8; vertex++) {
    const mirror = Array.from({ length: 8 }, (_, other) => other).find((other) => rig.positions[other * 3] === -rig.positions[vertex * 3] && rig.positions[other * 3 + 1] === rig.positions[vertex * 3 + 1] && rig.positions[other * 3 + 2] === rig.positions[vertex * 3 + 2])!;
    expect(warped[vertex]).toBeCloseTo(warped[mirror], 6);
  }
});

test('the stencil schema refuses a mask the engine does not know', () => {
  const stencil = (mask: unknown) => ({ slots: [{ id: 's', name: { en: 'S' }, hex: '#112233' }], layers: [{ slot: 's', mask }] });
  expect(validateSchema('catalogue-pattern.schema.json#/$defs/stencil', stencil({ all: [{ axis: 'y', from: 0, to: 1 }, { not: { bones: ['a'] } }] }))).toBe(null);
  expect(validateSchema('catalogue-pattern.schema.json#/$defs/stencil', stencil({ axis: 'w', from: 0, to: 1 }))).not.toBe(null);
  expect(validateSchema('catalogue-pattern.schema.json#/$defs/stencil', stencil({ run: 'rm' }))).not.toBe(null);
});

// ---- brush ----

const sheet = makeSheet(21, 0.01); // 20 cm square, a vertex every centimetre
const sheetEdges = buildAdjacency(sheet.indices, 441);
const CENTRE = 10 * 21 + 10; // the vertex at (0.1, 0.1)

test('a dab reaches the vertices inside its radius, full in the middle and fading to the edge', () => {
  const dab = collectDab(sheet.positions, sheetEdges, [CENTRE], [0.1, 0.1, 0], 0.035, 0.5);
  const weight = (vertex: number) => dab.weights[dab.vertices.indexOf(vertex)] ?? 0;
  expect(weight(CENTRE)).toBe(1);
  expect(weight(CENTRE + 1)).toBe(1); // 1 cm out: inside the hard half
  expect(weight(CENTRE + 3)).toBeGreaterThan(0);
  expect(weight(CENTRE + 3)).toBeLessThan(weight(CENTRE + 2));
  expect(weight(CENTRE + 4)).toBe(0); // 4 cm out: past the 3.5 cm radius
  // 37 lattice points lie within 3.5 cm of a lattice point.
  expect(dab.vertices).toHaveLength(37);
});

test('a brush smaller than the mesh\'s spacing still marks the one nearest vertex', () => {
  const dab = collectDab(sheet.positions, sheetEdges, [CENTRE, CENTRE + 1, CENTRE + 21], [0.104, 0.104, 0], 0.001, 0);
  expect(dab).toEqual({ vertices: [CENTRE], weights: [1] });
});

test('a dab walks the surface: a second sheet 2 mm under the first is not painted through', () => {
  const under = makeSheet(21, 0.01, -0.002);
  const positions = Float32Array.from([...sheet.positions, ...under.positions]);
  const indices = Uint32Array.from([...sheet.indices, ...Array.from(under.indices, (vertex) => vertex + 441)]);
  const dab = collectDab(positions, buildAdjacency(indices, 882), [CENTRE], [0.1, 0.1, 0], 0.03, 0);
  expect(dab.vertices.length).toBeGreaterThan(20);
  expect(dab.vertices.every((vertex) => vertex < 441)).toBe(true);
});

test('going over a place twice in one stroke does not build up; a second stroke does; a cancelled stroke leaves no trace', () => {
  const dense = new Uint8Array(441 * 4);
  const red = hexToLinear('#ff0000');
  const stroke = beginStroke(red);
  const dab = collectDab(sheet.positions, sheetEdges, [CENTRE], [0.1, 0.1, 0], 0.035, 1);
  const edge = CENTRE + 3;
  applyDab(dense, stroke, dab);
  const once = dense[edge * 4 + 3];
  expect(once).toBeGreaterThan(0);
  expect(once).toBeLessThan(255);
  expect(applyDab(dense, stroke, dab)).toEqual([]);
  expect(dense[edge * 4 + 3]).toBe(once);
  expect(Array.from(dense.subarray(CENTRE * 4, CENTRE * 4 + 4))).toEqual([255, 0, 0, 255]);
  expect(hasStrokeChanged(dense, stroke)).toBe(true);

  const again = beginStroke(red);
  applyDab(dense, again, dab);
  expect(dense[edge * 4 + 3]).toBeGreaterThan(once);
  expect(cancelStroke(dense, again)).toHaveLength(dab.vertices.length);
  expect(dense[edge * 4 + 3]).toBe(once);
});

test('the eraser takes paint back to the bare coat, and a stroke that changes nothing is no undo step', () => {
  const dense = new Uint8Array(441 * 4);
  const dab = collectDab(sheet.positions, sheetEdges, [CENTRE], [0.1, 0.1, 0], 0.02, 0);
  const nothing = beginStroke(null);
  applyDab(dense, nothing, dab);
  expect(hasStrokeChanged(dense, nothing)).toBe(false);
  applyDab(dense, beginStroke(hexToLinear('#3366cc')), dab);
  expect(dense[CENTRE * 4 + 3]).toBe(255);
  applyDab(dense, beginStroke(null), dab);
  expect(dense[CENTRE * 4 + 3]).toBe(0);
});

// ---- paint layer ----

test('a paint layer packs to its painted vertices and reads back from its saved form', () => {
  const dense = new Uint8Array(441 * 4);
  for (const vertex of [0, 5, 200, 440]) dense.set([10 + vertex % 200, 20, 30, 128 + (vertex % 100)], vertex * 4);
  const layer = packPaint(dense, sheet.positions, 'rev-a')!;
  expect(Array.from(layer.indices)).toEqual([0, 5, 200, 440]);
  const saved = JSON.parse(JSON.stringify(encodePaint(layer)));
  const read = decodePaint(saved)!;
  expect(read.indices).toEqual(layer.indices);
  expect(read.rgba).toEqual(layer.rgba);
  // Places are kept to 16 bits of the painted box: far finer than a vertex spacing.
  read.points.forEach((value, i) => expect(value).toBeCloseTo(layer.points[i], 5));
  expect(unpackPaint(read, sheet.positions, 'rev-a')).toEqual({ dense, moved: false });
  expect(packPaint(new Uint8Array(441 * 4), sheet.positions, 'rev-a')).toBeNull();
});

test('a saved layer that does not add up is dropped whole, never half read', () => {
  const dense = new Uint8Array(441 * 4);
  dense.set([1, 2, 3, 255], 40);
  dense.set([1, 2, 3, 255], 400);
  const saved = encodePaint(packPaint(dense, sheet.positions, 'rev-a')!);
  expect(decodePaint(saved)).not.toBeNull();
  expect(decodePaint(null)).toBeNull();
  expect(decodePaint({ ...saved, format: 'k9-paint-9' })).toBeNull();
  expect(decodePaint({ ...saved, data: saved.data.slice(0, -4) })).toBeNull();
  expect(decodePaint({ ...saved, data: '***' })).toBeNull();
  expect(decodePaint({ ...saved, count: 3 })).toBeNull();
  expect(decodePaint({ ...saved, vertexCount: 50 })).toBeNull(); // an index past the mesh
  expect(decodePaint({ ...saved, box: [0, 0, 0, 1, 1] })).toBeNull();
});

test('paint from another model moves to the nearest vertices of the new one, and says it moved', () => {
  const dense = new Uint8Array(441 * 4);
  dense.set([200, 100, 50, 255], CENTRE * 4);
  const layer = packPaint(dense, sheet.positions, 'rev-a')!;
  // The new model: the same square, meshed finer (a vertex every 5 mm).
  const finer = makeSheet(41, 0.005);
  const moved = unpackPaint(layer, finer.positions, 'rev-b');
  expect(moved.moved).toBe(true);
  const painted = Array.from({ length: 41 * 41 }, (_, vertex) => vertex).filter((vertex) => moved.dense[vertex * 4 + 3] > 0);
  expect(painted.length).toBeGreaterThan(1);
  for (const vertex of painted) {
    expect(Math.hypot(finer.positions[vertex * 3] - 0.1, finer.positions[vertex * 3 + 1] - 0.1)).toBeLessThanOrEqual(PAINT_TRANSFER_REACH_M);
    expect(Array.from(moved.dense.subarray(vertex * 4, vertex * 4 + 4))).toEqual([200, 100, 50, 255]);
  }
  // Same vertex count but another revision is still another model.
  expect(unpackPaint(layer, sheet.positions, 'rev-c').moved).toBe(true);
});

test('the point grid finds the nearest point, inside the cloud and from far outside it, and none past its reach', () => {
  const grid = buildPointGrid(sheet.positions, 0.013);
  expect(findNearest(grid, 0.1004, 0.0997, 0.001)).toBe(CENTRE);
  expect(findNearest(grid, -3, -3, 2)).toBe(0);
  expect(findNearest(grid, 9, 9, 0)).toBe(440);
  expect(findNearest(grid, 0.1, 0.1, 0.05, 0.02)).toBe(-1);
  expect(findNearest(buildPointGrid(new Float32Array(0), 1), 0, 0, 0)).toBe(-1);
});

// ---- ray ----

test('a ray hits the nearest face turned toward it, and says where on the triangle', () => {
  const hit = castRay(sheet.positions, sheet.indices, [0.1025, 0.1025, 1], [0, 0, -2])!;
  expect(hit.distance).toBeCloseTo(0.5, 6); // in units of the direction's length
  const corners = Array.from(sheet.indices.subarray(hit.triangle * 3, hit.triangle * 3 + 3));
  expect(corners).toContain(CENTRE);
  const x = corners.reduce((sum, vertex, k) => sum + sheet.positions[vertex * 3] * hit.weights[k], 0);
  expect(x).toBeCloseTo(0.1025, 6);
  expect(castRay(sheet.positions, sheet.indices, [0.1, 0.1, -1], [0, 0, 1])).toBeNull(); // from behind
  expect(castRay(sheet.positions, sheet.indices, [5, 5, 1], [0, 0, -1])).toBeNull(); // past the edge
  // The box rig from the front: the ray stops at its front face, not its back one.
  expect(castRay(rig.positions, rig.indices, [0, 0.5, 3], [0, 0, -1])!.distance).toBeCloseTo(2.9, 5);
});

// ---- the whole coat ----

test('the coat composes base, then pattern, then paint; paint from the file is what the mesh wears', () => {
  const coat: Coat = { baseHex: '#808080', lightness: 0, lighterBelly: false, pattern: null, paint: null };
  const hexOf = (rgb: Float32Array, vertex: number) => linearToHex(rgb[vertex * 3], rgb[vertex * 3 + 1], rgb[vertex * 3 + 2]);
  const plain = composeCoat(rig, coat, 'rev');
  expect(Array.from({ length: 8 }, (_, vertex) => hexOf(plain, vertex))).toEqual(Array(8).fill('#808080'));

  const pattern = { ref: 'p@1', seed: 1, colours: { top: '#ffffff' }, stencil: { slots: [{ id: 'top', name: { en: 'Top' }, hex: '#000000' }], layers: [{ slot: 'top', mask: { bones: ['knee'] } as Mask }] } };
  const patterned = composeCoat(rig, { ...coat, pattern }, 'rev');
  expect(Array.from({ length: 8 }, (_, vertex) => hexOf(patterned, vertex))).toEqual(isTop.map((top) => (top ? '#ffffff' : '#808080')));
  // A slot with no colour picked wears the stencil's own.
  expect(hexOf(composeCoat(rig, { ...coat, pattern: { ...pattern, colours: {} } }, 'rev'), isTop.indexOf(true))).toBe('#000000');

  const dense = new Uint8Array(8 * 4);
  const topVertex = isTop.indexOf(true);
  dense.set([255, 0, 0, 255], topVertex * 4);
  dense.set([255, 0, 0, 128], isTop.indexOf(false) * 4);
  const painted = composeCoat(rig, { ...coat, pattern, paint: packPaint(dense, rig.positions, 'rev') }, 'rev');
  expect(hexOf(painted, topVertex)).toBe('#ff0000');
  // Half covered: half way from the grey coat to red, in linear light.
  expect(linearToSrgb8(painted[isTop.indexOf(false) * 3 + 1])).toBe(linearToSrgb8(hexToLinear('#808080')[1] * (1 - 128 / 255)));
  expect(hexOf(painted, isTop.lastIndexOf(true))).toBe('#ffffff');
});
