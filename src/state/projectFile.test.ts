import { readFileSync } from 'node:fs';
import { expect, test } from 'vitest';
import type { PaintLayer } from '../engine/colour/paintLayer';
import { PROJECT_MAX_BYTES } from '../engine/limits';
import { readProjectFile, writeProjectFile } from './projectFile';
import { makeProject, type Project, type ProjectBreed } from './projectStore';

const BREED: ProjectBreed = { id: 'a-breed', assetRevision: 'a'.repeat(64), topologyRevision: 'b'.repeat(64), rigVersion: '0.1.0', lookVersion: '0.1.0' };
const project = (change: Partial<Project> = {}): Project & { breed: ProjectBreed } => ({ ...makeProject(), ...change, breed: BREED });

test('a saved project reads back as the same project', () => {
  const saved = project({
    fit: { 'fit.build': -0.4, 'fit.leg-length': 1 },
    parts: { ear: 'an-ear@1', tail: 'a-tail@2' },
    colour: { baseHex: '#5a3a26', base: 'a-colour@1', lightness: 0.3, lighterBelly: false, pattern: null, paint: null },
    pose: { schemaVersion: '0.1.0', rigVersion: '0.1.0', layers: ['a-pose@1'], controls: { headTurn: 0.5 }, overrides: { head: { fkDelta: [0, 0.087, 0, 0.996] } } },
    export: { printProfile: 'fdm', format: '3mf', size: { kind: 'ratio', oneTo: 12 } },
  });
  expect(readProjectFile(writeProjectFile(saved, '0.0.0'))).toEqual({ project: saved });
});

test('a new project, with nothing chosen, reads back too', () => {
  const saved = project();
  expect(readProjectFile(writeProjectFile(saved, '0.0.0'))).toEqual({ project: saved });
});

test('the saved-data fixture of schema 0.1.0 still opens', () => {
  const read = readProjectFile(readFileSync('tests/fixtures/project/ok.json', 'utf8'));
  expect('project' in read && read.project.breed.id).toBe('pug');
  expect('project' in read && read.project.export.printProfile).toBe('resin');
  expect('project' in read && read.project.pose?.layers).toEqual(['sit@1']);
  // Saved before parts existed: the dog wears the breed's own ears and tail.
  expect('project' in read && read.project.parts).toEqual({});
});

test('a file that is too big, not JSON, or not a project is refused with its code', () => {
  expect(readProjectFile(' '.repeat(PROJECT_MAX_BYTES + 1))).toEqual({ error: 'PROJECT-TOO-BIG' });
  expect(readProjectFile('not json')).toEqual({ error: 'PROJECT-NOT-JSON' });
  expect(readProjectFile('{"hello": 1}')).toEqual({ error: 'PROJECT-SCHEMA' });
  expect(readProjectFile(JSON.stringify({ ...JSON.parse(writeProjectFile(project(), '0.0.0')), extra: true }))).toEqual({ error: 'PROJECT-SCHEMA' });
});

test('a field of the wrong type falls back to its default instead of reaching the engine', () => {
  const file = JSON.parse(writeProjectFile(project(), '0.0.0'));
  file.fit = { proportions: { 'fit.build': 'wide', 'fit.leg-length': 0.5 }, parts: { ear: 7, tail: '../../etc', nose: 'a-nose@1' } };
  file.colour = { baseHex: '<script>', lightness: 'bright', lighterBelly: 'yes' };
  file.export = { printProfile: 'laser', format: 'obj', ratio: -3, targetHeightMm: 'tall' };
  const read = readProjectFile(JSON.stringify(file));
  expect('project' in read && read.project).toMatchObject({
    fit: { 'fit.leg-length': 0.5 },
    colour: { baseHex: null, lightness: 0, lighterBelly: true },
    export: makeProject().export,
  });
  // Not a reference, a path, and a kind that is not a part: none reaches the catalogue lookup.
  expect('project' in read && read.project.parts).toEqual({});
});

test('a pattern and hand paint are saved and read back: the same stencil, colours, seed and painted vertices', () => {
  const stencil = { slots: [{ id: 'socks', name: { en: 'Socks' }, hex: '#f2efe8' }], layers: [{ slot: 'socks', mask: { axis: 'y' as const, from: 0.2, to: 0.1 } }] };
  // Three painted vertices of a thousand, as packPaint leaves them: sparse, with where each one is at rest.
  const paint: PaintLayer = { topologyRevision: BREED.topologyRevision, vertexCount: 1000, indices: Uint32Array.of(3, 4, 900), rgba: Uint8Array.of(255, 255, 255, 255, 10, 20, 30, 128, 0, 0, 0, 1), points: Float32Array.of(0, 0.5, 0.25, -0.125, 0.5, 0.25, 0.0625, 0, -0.5) };
  const saved = project({ colour: { baseHex: '#2a2826', base: 'a-colour@1', lightness: 0, lighterBelly: true, pattern: { ref: 'a-pattern@1', stencil, colours: { socks: '#ffffff' }, seed: 7 }, paint } });
  const text = writeProjectFile(saved, '0.0.0');
  expect(JSON.parse(text).colour.paint.format).toBe('k9-paint-1');
  const read = readProjectFile(text);
  if (!('project' in read)) throw new Error(read.error);
  expect(read.project.colour.pattern).toEqual(saved.colour.pattern);
  const back = read.project.colour.paint!;
  expect([back.topologyRevision, back.vertexCount, Array.from(back.indices), Array.from(back.rgba)]).toEqual([paint.topologyRevision, 1000, [3, 4, 900], Array.from(paint.rgba)]);
  // Where each painted vertex is: kept to well under a millimetre (16 bits over the paint's own box).
  back.points.forEach((value, i) => expect(Math.abs(value - paint.points[i])).toBeLessThan(1e-4));
});

test('a pattern or paint that is not what the engine reads is dropped; the rest of the project opens', () => {
  const file = JSON.parse(writeProjectFile(project(), '0.0.0'));
  file.colour = { ...file.colour, pattern: { ref: 'a-pattern@1', stencil: { slots: [], layers: [{ slot: 'x', mask: { shader: 'evil' } }] }, colours: {}, seed: 1 }, paint: { format: 'k9-paint-9', data: 'AAAA' } };
  const read = readProjectFile(JSON.stringify(file));
  expect('project' in read && read.project.colour).toEqual(project().colour);
});

test("the owner's photos are saved and read back; one that is not a JPEG picture, or has no place, is dropped", () => {
  const photo = { dataUrl: 'data:image/jpeg;base64,/9j/4AAQ', aspect: 1.5, opacity: 0.4, place: { u: 0.1, v: -0.05, height: 0.8 }, balance: [1.1, 1, 0.9] as [number, number, number] };
  const text = writeProjectFile(project({ photos: { side: photo, top: { ...photo, balance: null } } }), '0.0.0');
  const read = readProjectFile(text);
  if (!('project' in read)) throw new Error(read.error);
  expect(read.project.photos).toEqual({ side: photo, top: { ...photo, balance: null } });
  // A project with no photos has no `photos` in its file: older builds and the saved-data fixture stay the same.
  expect(JSON.parse(writeProjectFile(project({}), '0.0.0'))).not.toHaveProperty('photos');

  // Untrusted: a URL that would fetch from elsewhere, a script, bad numbers. Each is dropped, the project opens.
  const file = JSON.parse(text);
  file.photos = {
    side: { ...photo, dataUrl: 'https://elsewhere.test/track.jpg' },
    front: { ...photo, dataUrl: 'data:text/html;base64,PHNjcmlwdD4=' },
    back: { ...photo, place: { u: 0, v: 0, height: 0 } },
    top: { ...photo, aspect: 'wide' },
    under: photo, // not a view
  };
  const bad = readProjectFile(JSON.stringify(file));
  if (!('project' in bad)) throw new Error(bad.error);
  expect(bad.project.photos).toEqual({});
});

test('a pose made by hand and the project\'s own poses are saved and read back; a file from before them still opens', () => {
  const pose = {
    schemaVersion: '0.1.0', rigVersion: '0.1.0', layers: ['a-pose@1'], controls: { headTurn: 0.5 },
    overrides: { head: { fkDelta: [0, 0.087, 0, 0.996] as [number, number, number, number] } },
    edits: { 'forearm.R': { fkDelta: [0.259, 0, 0, 0.966] as [number, number, number, number], owner: 'ik' as const } },
    bodyMoveNorm: [0, -0.1, 0.05] as [number, number, number],
    contacts: { 'front.L': { frame: 'rest-pelvis-height-v1', targetNorm: [0.2, 0.08, 0.6] as [number, number, number], contact: 'locked' } },
  };
  const saved = project({ pose, myPoses: [{ name: 'My pose 1', pose }] });
  expect(readProjectFile(writeProjectFile(saved, '0.0.0'))).toEqual({ project: saved });
  // An older file has neither field: no hand edits, no poses of its own.
  const read = readProjectFile(readFileSync('tests/fixtures/project/ok.json', 'utf8'));
  expect('project' in read && read.project.myPoses).toEqual([]);
  expect('project' in read && read.project.pose?.edits).toBeUndefined();
  // A hand edit that is not four numbers and an owner is refused with the file, before it can reach the engine.
  const bad = JSON.parse(writeProjectFile(saved, '0.0.0'));
  bad.pose.edits['forearm.R'] = { fkDelta: [0, 0, 1], owner: 'ik' };
  expect(readProjectFile(JSON.stringify(bad))).toEqual({ error: 'PROJECT-SCHEMA' });
});
