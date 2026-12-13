// k9 release: the compatible-revision rule, which decides whether a new package may replace the live one
// under the same breed id (spec §08, D-REOPEN-2).
import { REVISION_DRIFT_TOL_M } from '../../src/engine/limits.ts';

/** The parts of a breed manifest the rule reads. */
export interface RevisionFacts {
  topologyRevision: string;
  fit?: Record<string, unknown>;
  shapes?: string[];
  regions?: string[];
  shapeKeys?: string[];
  landmarks?: Record<string, number[]>;
}

/**
 * Input: the manifest that is live now and the one that would replace it. Output: every reason the new one is
 * not compatible, each naming the thing that broke; an empty list means it may be released. No side effects.
 * Why it matters: a saved project always opens on the live revision, so whatever the old revision offered
 * must still be there, in the same place. Anything refused here ships as a new breed id instead.
 * Trap: landmarks stand in for the golden landmarks of spec §09 until goldens exist; a manifest without
 * landmarks passes that part of the rule unchecked.
 */
export function checkCompatibleRevision(prev: RevisionFacts, next: RevisionFacts): string[] {
  const reasons: string[] = [];
  if (prev.topologyRevision !== next.topologyRevision) {
    reasons.push(`topologyRevision changed (${prev.topologyRevision.slice(0, 12)} to ${next.topologyRevision.slice(0, 12)}): the detail mesh's triangles differ`);
  }
  const requireKept = (kind: string, before: string[] = [], after: string[] = []) => {
    for (const id of before) if (!after.includes(id)) reasons.push(`${kind} "${id}" was removed`);
  };
  requireKept('fit control', Object.keys(prev.fit ?? {}), Object.keys(next.fit ?? {}));
  requireKept('shape', prev.shapes, next.shapes);
  requireKept('region', prev.regions, next.regions);
  requireKept('shape key', prev.shapeKeys, next.shapeKeys);

  for (const [id, was] of Object.entries(prev.landmarks ?? {})) {
    const now = next.landmarks?.[id];
    if (!now) { reasons.push(`landmark "${id}" was removed`); continue; }
    const movedM = Math.hypot(now[0] - was[0], now[1] - was[1], now[2] - was[2]);
    if (movedM > REVISION_DRIFT_TOL_M) {
      reasons.push(`landmark "${id}" moved ${(movedM * 1000).toFixed(2)} mm, over the ${REVISION_DRIFT_TOL_M * 1000} mm limit (REVISION_DRIFT_TOL_M)`);
    }
  }
  return reasons;
}
