// One Catmull-Clark step with OpenSubdiv's rules (what Blender's Subdivision Surface modifier runs), written as a
// sparse linear map from the parent vertices to the child vertices, plus the child cage (all quads).
// Child vertex order: [parent vertices][one per edge, edge order of buildTopology][one per face].
import { type Cage, buildTopology, edgeKey, type Topology } from './cage';
import { limitMap } from './limit';
import { addWeight, composeMaps, mapFromRows, type Row, type SparseMap } from './sparseMap';

export interface SubdivOptions {
  /** Blender "Keep Corners" (default): a boundary vertex with one face stays put. false = "All": boundary smooths too. */
  keepCorners?: boolean;
  /** Blender "Use Limit Surface" (its default ON): finish with the limit projection. Off = plain Catmull-Clark points. */
  limit?: boolean;
}

export interface SubdivResult {
  cage: Cage;
  /** Child vertex = weights over the parent vertices. */
  map: SparseMap;
}

type Rule = 'smooth' | 'crease' | 'corner';

/** Sdc vertex rule from how many incident edges are sharp. A corner vertex (keepCorners) is always Corner. */
const ruleFor = (sharpCount: number, corner: boolean): Rule => (corner || sharpCount >= 3 ? 'corner' : sharpCount === 2 ? 'crease' : 'smooth');

/** Mean of a face's vertices, added into `row` with the given scale (the face point, expressed over parents). */
function addFacePoint(row: Row, face: number[], scale: number): void {
  face.forEach((v) => addWeight(row, v, scale / face.length));
}

/** One step. Throws if an edge has 3+ faces. shortcut: no vertex creases, no non-uniform (Chaikin) creasing. */
export function subdivideOnce(cage: Cage, options: SubdivOptions = {}): SubdivResult {
  const keepCorners = options.keepCorners ?? true;
  const topo = buildTopology(cage);
  const [vertexCount, edgeCount] = [cage.vertexCount, topo.edges.length];
  const rows: Row[] = [];

  for (let v = 0; v < vertexCount; v++) rows.push(vertexRow(cage, topo, v, keepCorners));
  topo.edges.forEach((edge, e) => rows.push(edgeRow(cage, edge, topo.sharp[e])));
  cage.faces.forEach((face) => {
    const row: Row = new Map();
    addFacePoint(row, face, 1);
    rows.push(row);
  });

  const edgeId = (e: number) => vertexCount + e;
  const faces: number[][] = [];
  const sharpness = new Map<string, number>();
  cage.faces.forEach((face, f) => {
    face.forEach((v, i) => {
      const [here, before] = [topo.faceEdges[f][i], topo.faceEdges[f][(i + face.length - 1) % face.length]];
      faces.push([v, edgeId(here), vertexCount + edgeCount + f, edgeId(before)]);
    });
  });
  // Each crease loses 1 per level and splits into two child edges; boundary edges are inferred again from topology.
  topo.edges.forEach((edge, e) => {
    const child = Number.isFinite(topo.sharp[e]) ? topo.sharp[e] - 1 : 0;
    if (child > 0) [edge.a, edge.b].forEach((v) => sharpness.set(edgeKey(v, edgeId(e)), child));
  });
  return {
    cage: { vertexCount: vertexCount + edgeCount + cage.faces.length, faces, sharpness },
    map: mapFromRows(rows, vertexCount),
  };
}

/** Edge point: smooth = (a + b + f0 + f1) / 4, a crease edge slides to the midpoint by min(sharpness, 1). */
function edgeRow(cage: Cage, edge: Topology['edges'][number], sharp: number): Row {
  const w = Math.min(sharp, 1);
  const row: Row = new Map();
  if (w > 0) [edge.a, edge.b].forEach((v) => addWeight(row, v, w / 2));
  if (w < 1) {
    [edge.a, edge.b].forEach((v) => addWeight(row, v, (1 - w) / 4));
    edge.faces.forEach((f) => addFacePoint(row, cage.faces[f], (1 - w) / 4));
  }
  return row;
}

/** Vertex point. Semi-sharp creases blend the rule of this level with the rule of the next (sharpness - 1). */
function vertexRow(cage: Cage, topo: Topology, v: number, keepCorners: boolean): Row {
  const edges = topo.vertEdges[v];
  const corner = (keepCorners && topo.vertFaces[v].length === 1) || edges.length === 0; // a loose vertex stays put
  const parentSharp = edges.filter((e) => topo.sharp[e] > 0);
  const childSharp = edges.filter((e) => topo.sharp[e] > 1);
  const [parentRule, childRule] = [ruleFor(parentSharp.length, corner), ruleFor(childSharp.length, corner)];
  if (parentRule === childRule) return maskRow(cage, topo, v, parentRule, parentSharp);

  // Edges that stop being sharp this level carry the blend; two of them are averaged (OpenSubdiv's fractional weight).
  const fading = parentSharp.filter((e) => topo.sharp[e] <= 1).map((e) => topo.sharp[e]);
  const w = fading.reduce((sum, s) => sum + s, 0) / fading.length;
  const row: Row = new Map();
  for (const [rule, sharpEdges, scale] of [[parentRule, parentSharp, w], [childRule, childSharp, 1 - w]] as const) {
    for (const [col, weight] of maskRow(cage, topo, v, rule, sharpEdges)) addWeight(row, col, weight * scale);
  }
  return row;
}

function maskRow(cage: Cage, topo: Topology, v: number, rule: Rule, sharpEdges: number[]): Row {
  const row: Row = new Map();
  const other = (e: number) => (topo.edges[e].a === v ? topo.edges[e].b : topo.edges[e].a);
  if (rule === 'corner') addWeight(row, v, 1);
  else if (rule === 'crease') {
    addWeight(row, v, 0.75);
    sharpEdges.forEach((e) => addWeight(row, other(e), 0.125));
  } else {
    const n = topo.vertEdges[v].length;
    addWeight(row, v, (n - 2) / n);
    topo.vertEdges[v].forEach((e) => addWeight(row, other(e), 1 / (n * n)));
    topo.vertFaces[v].forEach((f) => addFacePoint(row, cage.faces[f], 1 / (n * n)));
  }
  return row;
}

/** Repeated application. `map` is the whole chain in one (child of level `levels` over the cage's vertices). */
export function subdivide(cage: Cage, levels: number, options: SubdivOptions = {}): SubdivResult & { maps: SparseMap[] } {
  const maps: SparseMap[] = [];
  let [current, total] = [cage, null as SparseMap | null];
  for (let i = 0; i < levels; i++) {
    const step = subdivideOnce(current, options);
    maps.push(step.map);
    total = total ? composeMaps(total, step.map) : step.map;
    current = step.cage;
  }
  if (options.limit && levels > 0) {
    const step = limitMap(current, options);
    maps.push(step);
    total = composeMaps(total!, step);
  }
  const identity = mapFromRows(Array.from({ length: cage.vertexCount }, (_, v) => new Map([[v, 1]])), cage.vertexCount);
  return { cage: current, map: total ?? identity, maps };
}
