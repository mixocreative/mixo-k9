// Counts the pairs of triangles of one mesh that cut through each other (spec §07 step 9, a solid check).
import { cross, dot, measureBounds, readVertex, subtract, type TriangleMesh, type Vec3 } from './triangleMesh';

// True if the triangle has corners strictly on both sides of the plane through a, b, c.
// Trap: this is what keeps touching from counting. A tag resting on a collar has an edge lying in the collar's
// face and nothing beyond it; without this test the shared line reads as a cut. Coordinates that are not
// axis-aligned can land a hair to either side of the plane, so touching parts must be unioned (§07 step 7)
// before this check, not left to it.
function straddlesPlane(triangle: Vec3[], [a, b, c]: Vec3[]): boolean {
  const normal = cross(subtract(b, a), subtract(c, a));
  const sides = triangle.map((corner) => dot(normal, subtract(corner, a)));
  return sides.some((side) => side > 0) && sides.some((side) => side < 0);
}

// True if the segment p-q passes from one side of triangle a-b-c to the other, through it.
function segmentPiercesTriangle(p: Vec3, q: Vec3, [a, b, c]: Vec3[]): boolean {
  const normal = cross(subtract(b, a), subtract(c, a));
  const sideP = dot(normal, subtract(p, a));
  const sideQ = dot(normal, subtract(q, a));
  if (sideP * sideQ >= 0) return false;
  const t = sideP / (sideP - sideQ);
  const hit: Vec3 = [p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]), p[2] + t * (q[2] - p[2])];
  // Edges count as inside: a segment through the seam between two triangles must not slip between them.
  return (
    dot(cross(subtract(b, a), subtract(hit, a)), normal) >= 0 &&
    dot(cross(subtract(c, b), subtract(hit, b)), normal) >= 0 &&
    dot(cross(subtract(a, c), subtract(hit, c)), normal) >= 0
  );
}

function trianglesCross(s: Vec3[], t: Vec3[]): boolean {
  if (!straddlesPlane(s, t) || !straddlesPlane(t, s)) return false;
  for (let edge = 0; edge < 3; edge++) {
    const next = (edge + 1) % 3;
    if (segmentPiercesTriangle(s[edge], s[next], t)) return true;
    if (segmentPiercesTriangle(t[edge], t[next], s)) return true;
  }
  return false;
}

/**
 * Input: a mesh with finite coordinates and welded vertices. Output: how many triangle pairs intersect.
 * No side effects. Trap: non-finite coordinates break the sort below; validateGeometry skips this check then.
 */
export function countSelfIntersections({ positions, indices }: TriangleMesh): number {
  const triangleCount = indices.length / 3;
  const low = new Float64Array(triangleCount * 3);
  const high = new Float64Array(triangleCount * 3);
  for (let triangle = 0; triangle < triangleCount; triangle++) {
    for (let axis = 0; axis < 3; axis++) {
      const a = positions[indices[triangle * 3] * 3 + axis];
      const b = positions[indices[triangle * 3 + 1] * 3 + axis];
      const c = positions[indices[triangle * 3 + 2] * 3 + axis];
      low[triangle * 3 + axis] = Math.min(a, b, c);
      high[triangle * 3 + axis] = Math.max(a, b, c);
    }
  }

  // Sweep along the longest axis: a triangle is compared only with those whose boxes overlap it on that axis.
  // shortcut: one-axis sweep, so a mesh with many triangles stacked across the sweep axis goes quadratic;
  // move to a grid or BVH when the P2/P5 export budgets (BUILD-PLAN) are measured on a real dog.
  const { min, max } = measureBounds(positions);
  const extent = subtract(max, min);
  const sweep = extent.indexOf(Math.max(...extent));
  const order = Uint32Array.from({ length: triangleCount }, (_, i) => i).sort(
    (s, t) => low[s * 3 + sweep] - low[t * 3 + sweep],
  );

  const corners = (triangle: number): Vec3[] =>
    [0, 1, 2].map((corner) => readVertex(positions, indices[triangle * 3 + corner]));
  const boxesOverlap = (s: number, t: number): boolean =>
    [0, 1, 2].every((axis) => low[s * 3 + axis] <= high[t * 3 + axis] && low[t * 3 + axis] <= high[s * 3 + axis]);
  // shortcut: triangles that share a vertex are skipped, because neighbours always touch there; a fold where a
  // triangle cuts its own neighbour is missed. Upgrade with the Gate A2 self-intersection work (DECISIONS O-SELF).
  const shareVertex = (s: number, t: number): boolean => {
    for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) if (indices[s * 3 + i] === indices[t * 3 + j]) return true;
    return false;
  };

  let pairs = 0;
  for (let i = 0; i < triangleCount; i++) {
    const s = order[i];
    for (let j = i + 1; j < triangleCount && low[order[j] * 3 + sweep] <= high[s * 3 + sweep]; j++) {
      const t = order[j];
      if (boxesOverlap(s, t) && !shareVertex(s, t) && trianglesCross(corners(s), corners(t))) pairs++;
    }
  }
  return pairs;
}
