import { expect, test } from 'vitest';
import type { MeshData } from '../../contracts/meshData';
import { readStl } from '../export/readStl';
import { makeBox } from '../export/testMeshes';
import { joinMeshes } from '../export/triangleMesh';
import { validateGeometry } from '../export/validateGeometry';
import { writeStl } from '../export/writeStl';
import { quatFromAxisDeg } from '../math3d';
import { solveSkeleton } from '../pose/solveSkeleton';
import { resolveDogState } from '../resolveDogState';
import { cutOwnSkin } from './cutOwnSkin';
import { findRootAnchor, fitPart, posePart, readJointHead } from './fitPart';
import { poseParts, prepareParts } from './joinParts';

type Joint = [name: string, parent: number, head: [number, number, number]];

// A box whose vertices each follow one joint, on a rig of unturned joints at the given places.
function makeRigged(min: [number, number, number], max: [number, number, number], joints: Joint[], jointOf: (y: number) => number): MeshData {
  const box = makeBox(min, max);
  const count = box.positions.length / 3;
  return {
    ...box,
    colours: null,
    joints: Uint16Array.from({ length: count * 4 }, (_, i) => (i % 4 === 0 ? jointOf(box.positions[(i / 4) * 3 + 1]) : 0)),
    weights: Float32Array.from({ length: count * 4 }, (_, i) => (i % 4 === 0 ? 1 : 0)),
    morphs: [],
    skeleton: {
      names: joints.map(([name]) => name),
      parents: joints.map(([, parent]) => parent),
      order: joints.map((_, joint) => joint),
      restT: Float32Array.from(joints.flatMap(([, parent, head]) => head.map((value, axis) => value - (parent < 0 ? 0 : joints[parent][2][axis])))),
      restR: Float32Array.from(joints.flatMap(() => [0, 0, 0, 1])),
      restS: Float32Array.from(joints.flatMap(() => [1, 1, 1])),
      inverseBinds: Float32Array.from(joints.flatMap(([, , head]) => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -head[0], -head[1], -head[2], 1])),
      parentMatrix: Float32Array.from([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]),
      parentRotation: [0, 0, 0, 1],
    },
  };
}

// The breed: a head 0.4 m wide whose top half is its own left ear's skin, the left ear's root joint in the middle
// of its top (so the hole the ear leaves is centred on the joint, as on a well-rigged breed). Its ear HANGS: the
// second ear joint is below the first, 0.2 m away. The right ear's bones exist and hold no skin.
const BREED_JOINTS: Joint[] = [['head', -1, [0, 0, 0]], ['ear.01.L', 0, [0.1, 1, 0]], ['ear.02.L', 1, [0.1, 0.8, 0]], ['ear.01.R', 0, [-0.1, 1, 0]], ['ear.02.R', 3, [-0.1, 0.8, 0]]];
const makeBreed = (joints = BREED_JOINTS) => makeRigged([-0.1, 0.6, -0.2], [0.3, 1, 0.2], joints, (y) => (y > 0.8 ? 1 : 0));
// The part: an ear that STANDS, authored on a master rig twice the size (its chain is 0.4 m), away from the origin.
const makePart = () => makeRigged([0.9, -0.1, -0.1], [1.1, 0.4, 0.1], [['ear.01.L', -1, [1, 0, 0]], ['ear.02.L', 0, [1, 0.4, 0]]], (y) => (y > 0.2 ? 1 : 0));

const bounds = (positions: Float32Array) => validateGeometry({ positions, indices: new Uint32Array() }).bounds;
const atRest = (mesh: MeshData) => solveSkeleton(mesh.skeleton, {}).skinMatrices;

test('readJointHead finds a joint at rest from its inverse bind', () => {
  expect(readJointHead(makeBreed().skeleton, 2)).toEqual([expect.closeTo(0.1), expect.closeTo(0.8), expect.closeTo(0)]);
});

test('a part lands with its root on the breed\'s chain root, sized by chain length, and is not turned', () => {
  const fitted = fitPart(makePart(), makeBreed(), 'L')!;
  // Half size (0.2 m of chain over 0.4), about the root joint at (0.1, 1, 0): still standing up.
  const { min, max } = bounds(fitted.mesh.positions);
  [0.05, 0.95, -0.05].forEach((value, axis) => expect(min[axis]).toBeCloseTo(value));
  [0.15, 1.2, 0.05].forEach((value, axis) => expect(max[axis]).toBeCloseTo(value));
  expect(Array.from(fitted.pivots)).toEqual([0.1, 1, 0, 0.1, 1.2, 0].map((value) => expect.closeTo(value)));
  expect(fitted.bones).toEqual([1, 2]);
});

test('a part goes on the hole its own skin leaves, not on a joint that floats off the skin', () => {
  // The fault of the fitted draft breeds: the master's joints, a skin that moved. Here the ear's root joint is
  // 0.3 m above the head and 0.2 m to the side of the hole; rooted there the part would hang in the air.
  const joints = BREED_JOINTS.map(([name, parent, head]): Joint => (name === 'ear.01.L' ? [name, parent, [0.3, 1.3, 0]] : [name, parent, head]));
  const fitted = fitPart(makePart(), makeBreed(joints), 'L')!;
  expect(Array.from(fitted.pivots.subarray(0, 3))).toEqual([0.1, 1, 0].map((value) => expect.closeTo(value)));
  // The part's foot is below the cap (y = 1) and its top above: the two cross, which is what the rebuild joins.
  const { min, max } = bounds(fitted.mesh.positions);
  expect(min[1]).toBeLessThan(1);
  expect(max[1]).toBeGreaterThan(1);
});

test('findRootAnchor keeps a joint\'s depth inside the body, up to the hole\'s radius, and never leaves it outside', () => {
  // A square hole of half-side 1 in the plane y = 0, wound as cutOwnSkin winds it for a body below it.
  const positions = Float32Array.from([-1, 0, -1, -1, 0, 1, 1, 0, 1, 1, 0, -1]);
  const rim = [3, 2, 1, 0];
  const radius = Math.SQRT2;
  expect(findRootAnchor(positions, rim, [0.5, 2, 0.5])).toEqual([0, 0, 0].map((value) => expect.closeTo(value))); // outside: onto the hole
  expect(findRootAnchor(positions, rim, [0.5, -0.4, 0.5])).toEqual([0, -0.4, 0].map((value) => expect.closeTo(value))); // inside: its depth
  expect(findRootAnchor(positions, rim, [0, -9, 0])).toEqual([0, -radius, 0].map((value) => expect.closeTo(value))); // too deep: one radius
});

test('the right side is the mirror in X, on the right bones, still wound outward', () => {
  const fitted = fitPart(makePart(), makeBreed(), 'R')!;
  expect(fitted.bones).toEqual([3, 4]);
  const { min, max } = bounds(fitted.mesh.positions);
  expect([min[0], max[0]]).toEqual([expect.closeTo(-0.15), expect.closeTo(-0.05)]);
  expect(validateGeometry(fitted.mesh).signedVolume).toBeGreaterThan(0);
});

test('a breed without one of the part\'s bones is not fitted', () => {
  const breed = makeBreed();
  breed.skeleton.names[2] = 'other';
  expect(fitPart(makePart(), breed, 'L')).toBeNull();
});

test('at rest a posed part is the fitted part, raised by the lift', () => {
  const breed = makeBreed();
  const fitted = fitPart(makePart(), breed, 'L')!;
  const posed = posePart(fitted, atRest(breed), [], 0.25);
  posed.forEach((value, i) => expect(value).toBeCloseTo(fitted.mesh.positions[i] + (i % 3 === 1 ? 0.25 : 0)));
});

test('a part follows the body and its own chain: each joint turns about the PART\'s joint, not the breed\'s', () => {
  const breed = makeBreed();
  const fitted = fitPart(makePart(), breed, 'L')!;
  // The tip joint alone, a quarter turn about Z (up goes to −X). The part's tip joint is at (0.1, 1.2, 0); the
  // breed's is 0.4 m below it. Turned about the breed's, the tip would fly off to x = 0.5.
  const tip = posePart(fitted, solveSkeleton(breed.skeleton, { 'ear.02.L': quatFromAxisDeg([0, 0, 1], 90) }).skinMatrices, [], 0);
  const tipBox = bounds(tip);
  expect(tipBox.max[1]).toBeCloseTo(1.25); // what was 0.05 m wide either side of the joint is now 0.05 m above it
  expect(tipBox.min[0]).toBeCloseTo(0.05);
  // The head turns: the whole part goes round the head's joint (the origin) with it.
  const all = posePart(fitted, solveSkeleton(breed.skeleton, { head: quatFromAxisDeg([0, 0, 1], 90) }).skinMatrices, [], 0);
  const allBox = bounds(all);
  expect([allBox.min[0], allBox.max[0]]).toEqual([expect.closeTo(-1.2), expect.closeTo(-0.95)]);
  expect([allBox.min[1], allBox.max[1]]).toEqual([expect.closeTo(0.05), expect.closeTo(0.15)]);
});

test('a fit morph that moves the breed\'s own ear moves the part as far', () => {
  const breed = makeBreed();
  // Pushes the top of the head (the own ear's skin) 0.3 m forward.
  breed.morphs = [{ name: 'fit.long.max', deltas: Float32Array.from({ length: breed.positions.length }, (_, i) => (i % 3 === 2 && breed.positions[i - 1] > 0.8 ? 0.3 : 0)) }];
  const fitted = fitPart(makePart(), breed, 'L')!;
  const posed = posePart(fitted, atRest(breed), [0.5], 0);
  expect(bounds(posed).min[2]).toBeCloseTo(-0.05 + 0.15);
});

test('cutting the own skin off leaves one rim, and the cap over it closes the body again', () => {
  const breed = makeBreed();
  const own = Uint8Array.from({ length: 8 }, (_, vertex) => (breed.positions[vertex * 3 + 1] > 0.8 ? 1 : 0));
  const cut = cutOwnSkin(breed.indices, own);
  expect(cut.indices.length).toBe(breed.indices.length - 6);
  expect(cut.loops.map((loop) => loop.length)).toEqual([4]);

  const prepared = prepareParts(breed, [{ mesh: makePart(), sides: ['L', 'R'] }]);
  expect(prepared.fitted.length).toBe(2);
  const state = resolveDogState(breed, [], null);
  const added = poseParts(prepared, state);
  // Read back as an STL does, by position: the capped body and the two ears are three closed, outward surfaces.
  const whole = validateGeometry(readStl(writeStl(joinMeshes({ positions: state.positions, indices: prepared.cut.indices }, added))), 3);
  expect([whole.boundaryEdges, whole.overSharedEdges, whole.misorientedEdges, whole.partCount]).toEqual([0, 0, 0, 3]);
  expect(whole.signedVolume).toBeGreaterThan(0);
});

test('where two holes meet at one vertex, the faces round it go too, so every rim can be capped', () => {
  // A sheet of 4 × 4 squares (5 × 5 vertices). Two squares that share only the middle vertex are marked: cut
  // as marked, the rim is a figure of eight. With the faces round that vertex gone it is one hole of 2 × 2.
  const at = (column: number, row: number) => row * 5 + column;
  const indices: number[] = [];
  for (let row = 0; row < 4; row++) {
    for (let column = 0; column < 4; column++) {
      indices.push(at(column, row), at(column + 1, row), at(column + 1, row + 1), at(column, row), at(column + 1, row + 1), at(column, row + 1));
    }
  }
  const own = new Uint8Array(25);
  for (const [column, row] of [[1, 2], [2, 2], [1, 3], [2, 3], [2, 1], [3, 1], [3, 2]]) own[at(column, row)] = 1;
  const cut = cutOwnSkin(Uint32Array.from(indices), own);
  expect(cut.indices.length).toBe((32 - 8) * 3);
  expect(cut.loops.map((loop) => loop.length)).toEqual([8]);
});

// A socket base (D-PARTS-3): the head holds all its skin, the ear chain none, and the top face is the left ear's
// socket patch, tagged as the export writes it. An open part (its root face missing) seats on it.
const makeSocketBreed = (joints = BREED_JOINTS) => ({ ...makeRigged([-0.1, 0.6, -0.2], [0.3, 1, 0.2], joints, () => 0), regions: { region_ear_own_l: Float32Array.from({ length: 8 }, (_, v) => (v === 2 || v === 3 || v === 6 || v === 7 ? 1 : 0.4)) } });
const makeOpenPart = () => {
  const part = makePart();
  const isFoot = (v: number) => part.positions[v * 3 + 1] < 0;
  const faces = Array.from({ length: part.indices.length / 3 }, (_, t) => part.indices.subarray(t * 3, t * 3 + 3));
  return { ...part, indices: Uint32Array.from(faces.filter((face) => !Array.from(face).every(isFoot)).flatMap((face) => Array.from(face))) };
};

test('on a socket base an open part seats on the socket ring: the patch goes, no cap, and the export is one closed solid', () => {
  const breed = makeSocketBreed();
  const prepared = prepareParts(breed, [{ mesh: makeOpenPart(), sides: ['L'] }]);
  expect(prepared.fitted[0].seat).toHaveLength(4);
  expect(prepared.cut.indices.length).toBe(breed.indices.length - 6);
  expect(prepared.cut.loops).toEqual([]);
  const state = resolveDogState(breed, [], null);
  const whole = validateGeometry(readStl(writeStl(joinMeshes({ positions: state.positions, indices: prepared.cut.indices }, poseParts(prepared, state)))));
  expect([whole.boundaryEdges, whole.overSharedEdges, whole.misorientedEdges, whole.partCount]).toEqual([0, 0, 0, 1]);
  expect(whole.signedVolume).toBeGreaterThan(0);
});

test('on a socket base a closed part does not seat: nothing is cut, the part stands on the patch for the union', () => {
  const floating = BREED_JOINTS.map(([name, parent, head]): Joint => (name === 'ear.01.L' ? [name, parent, [0.3, 1.3, 0]] : [name, parent, head]));
  const fitted = fitPart(makePart(), makeSocketBreed(floating), 'L')!;
  expect(fitted.seat).toBeNull();
  expect(fitted.own.some((flag) => flag)).toBe(false);
  // Rooted on the middle of the socket, not on the joint.
  expect(Array.from(fitted.pivots.subarray(0, 3))).toEqual([0.1, 1, 0].map((value) => expect.closeTo(value)));
});

test('a shipped breed (its chain holds its own ear) keeps cutting by skin even where it is tagged too', () => {
  const breed = { ...makeBreed(), regions: { region_ear_own_l: new Float32Array(8) } };
  const fitted = fitPart(makePart(), breed, 'L')!;
  expect(fitted.seat).toBeNull();
  expect(fitted.own.reduce((sum, flag) => sum + flag, 0)).toBe(4);
});
