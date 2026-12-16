// Edge and vertex adjacency of a quad/n-gon cage, plus the crease data a subdivision step reads.

/** A cage: faces over vertex indices, and the crease sharpness of the interior edges that have one. */
export interface Cage {
  vertexCount: number;
  faces: number[][];
  /** Edge key (see edgeKey) -> OpenSubdiv sharpness (> 0). Boundary edges are not listed: they are inferred. */
  sharpness: Map<string, number>;
}

export const edgeKey = (a: number, b: number): string => (a < b ? `${a},${b}` : `${b},${a}`);

/**
 * Blender stores an edge crease as 0..1; OpenSubdiv wants a sharpness that loses 1 per level.
 * Blender's own conversion is crease^2 * 10 (verified against Blender 5.2 in the parity test).
 */
export const creaseToSharpness = (crease: number): number => crease * crease * 10;

export interface Topology {
  edges: { a: number; b: number; faces: number[] }[];
  /** faceEdges[f][i] = the edge from faces[f][i] to faces[f][i+1]. */
  faceEdges: number[][];
  vertEdges: number[][];
  vertFaces: number[][];
  /** Per edge: Infinity on the boundary, else the cage's sharpness (0 = smooth). */
  sharp: number[];
}

/** Throws on an edge shared by 3+ faces: the rules here are the manifold ones. */
export function buildTopology(cage: Cage): Topology {
  const index = new Map<string, number>();
  const edges: Topology['edges'] = [];
  const vertEdges: number[][] = Array.from({ length: cage.vertexCount }, () => []);
  const vertFaces: number[][] = Array.from({ length: cage.vertexCount }, () => []);
  const faceEdges = cage.faces.map((face, f) =>
    face.map((a, i) => {
      const b = face[(i + 1) % face.length];
      const key = edgeKey(a, b);
      let e = index.get(key);
      if (e === undefined) {
        e = edges.length;
        index.set(key, e);
        edges.push({ a, b, faces: [] });
        vertEdges[a].push(e);
        vertEdges[b].push(e);
      }
      edges[e].faces.push(f);
      return e;
    }),
  );
  cage.faces.forEach((face, f) => face.forEach((v) => vertFaces[v].push(f)));
  if (edges.some((edge) => edge.faces.length > 2)) throw new Error('subdiv: an edge is shared by more than two faces.');
  const sharp = edges.map((edge) => (edge.faces.length === 1 ? Infinity : (cage.sharpness.get(edgeKey(edge.a, edge.b)) ?? 0)));
  return { edges, faceEdges, vertEdges, vertFaces, sharp };
}
