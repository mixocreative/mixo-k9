// The compatible-revision rule (spec §08, part of T14): what `k9 release` lets replace a live breed revision.
// The three manifests are files so the schema-check guard keeps them real manifests.
import { readFileSync } from 'node:fs';
import { expect, test } from 'vitest';
import { REVISION_DRIFT_TOL_M } from '../../src/engine/limits';
import { checkCompatibleRevision, type RevisionFacts } from '../../tools/k9/checkCompatibleRevision';

const read = (name: string): RevisionFacts => JSON.parse(readFileSync(`tests/fixtures/manifest/${name}.json`, 'utf8'));
const live = read('revision-live');

test('a revision that only adds, and moves a landmark within the limit, is compatible', () => {
  expect(checkCompatibleRevision(live, read('revision-compatible'))).toEqual([]);
  expect(checkCompatibleRevision(live, live)).toEqual([]);
});

test('the refused fixture is refused, naming every thing it broke', () => {
  expect(checkCompatibleRevision(live, read('revision-refused'))).toEqual([
    expect.stringContaining('topologyRevision changed'),
    'fit control "legLength" was removed',
    'shape "tail-curled" was removed',
    'region "belly" was removed',
    'shape key "fit.legLength.max" was removed',
    expect.stringMatching(/landmark "pelvis" moved 2\.00 mm/),
    'landmark "neckHead" was removed',
  ]);
});

test('each part of the rule refuses on its own', () => {
  const only = (change: Partial<RevisionFacts>) => checkCompatibleRevision(live, { ...live, ...change });
  expect(only({ topologyRevision: 'f'.repeat(64) })).toHaveLength(1);
  expect(only({ regions: ['body'] })).toEqual(['region "belly" was removed']);
  expect(only({ shapes: undefined })).toHaveLength(2);
});

test('the landmark limit is REVISION_DRIFT_TOL_M: just inside passes, just outside is refused', () => {
  const moved = (byM: number) => checkCompatibleRevision(live, { ...live, landmarks: { ...live.landmarks, pelvis: [byM, 0.2, -0.1] } });
  expect(moved(REVISION_DRIFT_TOL_M * 0.99)).toEqual([]);
  expect(moved(REVISION_DRIFT_TOL_M * 1.01)).toHaveLength(1);
});
