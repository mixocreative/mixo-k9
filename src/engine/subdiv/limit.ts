// Limit-surface projection: Blender's "Use Limit Surface" (default ON, and what the dog heads use) moves every vertex
// of the last level onto the surface infinite subdivision would give. As a sparse map over the last level's vertices.
import { type Cage, buildTopology } from './cage';
import { addWeight, mapFromRows, type Row, type SparseMap } from './sparseMap';
import type { SubdivOptions } from './subdivide';

/** Needs an all-quad cage (any level >= 1): the smooth stencil takes the vertex diagonally opposite in each face. */
export function limitMap(cage: Cage, options: SubdivOptions = {}): SparseMap {
  const keepCorners = options.keepCorners ?? true;
  const topo = buildTopology(cage);
  const rows: Row[] = [];
  for (let v = 0; v < cage.vertexCount; v++) {
    const row: Row = new Map();
    const edges = topo.vertEdges[v];
    const other = (e: number) => (topo.edges[e].a === v ? topo.edges[e].b : topo.edges[e].a);
    const sharp = edges.filter((e) => topo.sharp[e] > 0);
    const corner = (keepCorners && topo.vertFaces[v].length === 1) || sharp.length >= 3 || edges.length === 0;
    const sharpRow = (rule: 'smooth' | 'crease' | 'corner', scale: number) => {
      if (rule === 'corner') addWeight(row, v, scale);
      else if (rule === 'crease') {
        addWeight(row, v, (4 / 6) * scale);
        sharp.forEach((e) => addWeight(row, other(e), scale / 6));
      } else {
        // Smooth: (n^2 v + 4 sum(edge neighbours) + sum(face diagonals)) / (n (n + 5)).
        const n = edges.length;
        const d = n * (n + 5);
        addWeight(row, v, (scale * n * n) / d);
        edges.forEach((e) => addWeight(row, other(e), (scale * 4) / d));
        topo.vertFaces[v].forEach((f) => {
          const face = cage.faces[f];
          if (face.length !== 4) throw new Error('limitMap: needs a quad cage (subdivide at least once).');
          addWeight(row, face[(face.indexOf(v) + 2) % 4], scale / d);
        });
      }
    };
    // A crease still below 1 is only part sharp: blend with the smooth stencil by its sharpness.
    const w = sharp.length === 2 ? Math.min(1, ...sharp.map((e) => topo.sharp[e])) : 1;
    if (corner) sharpRow('corner', 1);
    else if (sharp.length === 2) {
      sharpRow('crease', w);
      sharpRow('smooth', 1 - w);
    } else sharpRow('smooth', 1);
    rows.push(row);
  }
  return mapFromRows(rows, cage.vertexCount);
}
