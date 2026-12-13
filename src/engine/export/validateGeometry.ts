// Measures one exported mesh against the solid checks of spec §07 step 9 and returns the numbers; it judges nothing.
// decideExportLabel turns this report into Printable or Failed (D-LABEL-1).
import { DEGENERATE_TRIANGLE_SIN_TOL } from '../limits';
import { countSelfIntersections } from './countSelfIntersections';
import { cross, dot, measureBounds, readVertex, subtract, type Bounds, type TriangleMesh } from './triangleMesh';

export interface ValidationReport {
  triangleCount: number;
  /** Coordinates that are NaN or infinite. */
  nonFiniteCoords: number;
  /** Triangles with a repeated vertex or three vertices in a line. */
  degenerateTriangles: number;
  /** Edges with one face: holes. */
  boundaryEdges: number;
  /** Edges with three or more faces. */
  overSharedEdges: number;
  /** Edges whose two faces run along them in the same direction: one of the two is flipped. */
  misorientedEdges: number;
  /** In the mesh's own unit cubed; positive when the faces wind outward. */
  signedVolume: number;
  partCount: number;
  intendedParts: number;
  /** Pairs of triangles that cut through each other. */
  selfIntersections: number;
  bounds: Bounds;
  /** Profile warnings (feature thickness, text height, overhangs). They never decide the label. */
  warnings: string[];
}

// Faces per edge are counted in one number per edge: the low half counts faces running low vertex to high
// vertex, the high half counts faces running the other way.
const BACKWARD = 1 << 16;

/**
 * Input: an indexed mesh in any one unit, and how many separate parts the person asked for (one unless they
 * chose separate parts). Output: the report. No side effects.
 * Throws RangeError on a mesh that is malformed rather than unprintable (an index past the last vertex).
 *
 * Trap: parts and edges are found by vertex number, not position. A mesh with duplicated vertices (a GLB split
 * at UV seams, a raw STL) reads as all holes. Validate the re-imported file (readStl welds), never the evaluator's
 * output.
 * Trap: a cavity inside a hollowed print is a closed surface of its own and counts as a part here; the hollowing
 * step (DECISIONS O-OBJECT) must pass intendedParts to match, or this rule changes with it.
 */
export function validateGeometry(mesh: TriangleMesh, intendedParts = 1): ValidationReport {
  const { positions, indices } = mesh;
  const vertexCount = positions.length / 3;
  if (positions.length % 3 !== 0 || indices.length % 3 !== 0) {
    throw new RangeError('validateGeometry: positions and indices must each hold a multiple of three values.');
  }
  for (const index of indices) {
    if (index >= vertexCount) throw new RangeError(`validateGeometry: index ${index} is past the last vertex.`);
  }

  let nonFiniteCoords = 0;
  for (const coord of positions) if (!Number.isFinite(coord)) nonFiniteCoords++;

  // Union-find over vertices: two vertices are in one part if a chain of triangles joins them.
  const parent = Uint32Array.from({ length: vertexCount }, (_, i) => i);
  const findRoot = (vertex: number): number => {
    while (parent[vertex] !== vertex) vertex = parent[vertex] = parent[parent[vertex]];
    return vertex;
  };

  const facesPerEdge = new Map<number, number>();
  const countEdge = (from: number, to: number): void => {
    const key = Math.min(from, to) * vertexCount + Math.max(from, to);
    facesPerEdge.set(key, (facesPerEdge.get(key) ?? 0) + (from < to ? 1 : BACKWARD));
  };

  let degenerateTriangles = 0;
  let sixVolumes = 0;
  for (let i = 0; i < indices.length; i += 3) {
    const [ia, ib, ic] = [indices[i], indices[i + 1], indices[i + 2]];
    const [a, b, c] = [readVertex(positions, ia), readVertex(positions, ib), readVertex(positions, ic)];
    const [ab, ac] = [subtract(b, a), subtract(c, a)];
    const normal = cross(ab, ac);
    // Compared as sines so the test means the same in metres and in millimetres. `<=` so a zero-length edge fails.
    if (dot(normal, normal) <= DEGENERATE_TRIANGLE_SIN_TOL ** 2 * dot(ab, ab) * dot(ac, ac)) degenerateTriangles++;
    // A triangle with a repeated vertex would add the same edge once each way and hide the hole it leaves.
    if (ia === ib || ib === ic || ic === ia) continue;
    countEdge(ia, ib);
    countEdge(ib, ic);
    countEdge(ic, ia);
    parent[findRoot(ib)] = findRoot(ia);
    parent[findRoot(ic)] = findRoot(ia);
    sixVolumes += dot(a, cross(b, c));
  }

  let boundaryEdges = 0;
  let overSharedEdges = 0;
  let misorientedEdges = 0;
  for (const faces of facesPerEdge.values()) {
    const forward = faces % BACKWARD;
    const backward = (faces - forward) / BACKWARD;
    if (forward + backward === 1) boundaryEdges++;
    else if (forward + backward > 2) overSharedEdges++;
    else if (forward !== backward) misorientedEdges++;
  }

  const roots = new Set<number>();
  for (const index of indices) roots.add(findRoot(index));

  return {
    triangleCount: indices.length / 3,
    nonFiniteCoords,
    degenerateTriangles,
    boundaryEdges,
    overSharedEdges,
    misorientedEdges,
    signedVolume: sixVolumes / 6,
    partCount: roots.size,
    intendedParts,
    selfIntersections: nonFiniteCoords === 0 ? countSelfIntersections(mesh) : 0,
    bounds: measureBounds(positions),
    // Stub: no profile check exists until the coupons (BUILD-PLAN) set the minimums in limits.ts, so there is
    // never a warning yet. When one is added it takes the print profile and writes its code here.
    warnings: [],
  };
}
