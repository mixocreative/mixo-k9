import { readFileSync } from 'node:fs';
import { expect, test } from 'vitest';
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
