// Colour transfer (spec §07 step 8): gives every vertex of the mesh that is written the colour of the nearest
// point on the coloured surface it was made from. The written mesh never has the detail mesh's vertices: a
// plain export is re-imported and welded, a folded dog is rebuilt on a grid (D-SELF-2), a swapped part brings
// its own. One rule covers all three. Pure.
import { buildPointGrid, findNearest } from '../colour/pointGrid';
import { dot, measureBounds, readVertex, subtract, type TriangleMesh, type Vec3 } from './triangleMesh';

/** The nearest point of triangle abc to p, as shares of a, b and c (Ericson, Real-Time Collision Detection §5.1.5). */
function nearestOnTriangle(p: Vec3, a: Vec3, b: Vec3, c: Vec3): Vec3 {
  const [ab, ac, ap] = [subtract(b, a), subtract(c, a), subtract(p, a)];
  const [d1, d2] = [dot(ab, ap), dot(ac, ap)];
  if (d1 <= 0 && d2 <= 0) return [1, 0, 0];
  const bp = subtract(p, b);
  const [d3, d4] = [dot(ab, bp), dot(ac, bp)];
  if (d3 >= 0 && d4 <= d3) return [0, 1, 0];
  const vc = d1 * d4 - d3 * d2;
  if (vc <= 0 && d1 >= 0 && d3 <= 0) { const v = d1 / (d1 - d3); return [1 - v, v, 0]; }
  const cp = subtract(p, c);
  const [d5, d6] = [dot(ab, cp), dot(ac, cp)];
  if (d6 >= 0 && d5 <= d6) return [0, 0, 1];
  const vb = d5 * d2 - d1 * d6;
  if (vb <= 0 && d2 >= 0 && d6 <= 0) { const w = d2 / (d2 - d6); return [1 - w, 0, w]; }
  const va = d3 * d6 - d5 * d4;
  if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) { const w = (d4 - d3) / (d4 - d3 + (d5 - d6)); return [0, 1 - w, w]; }
  const sum = va + vb + vc;
  return [va / sum, vb / sum, vc / sum];
}

/**
 * Input: the coloured surface (positions, indices, and r, g, b per vertex) and the positions to colour, all in
 * one unit and one frame. Output: r, g, b per target vertex.
 * How: the source vertex nearest the target, then the nearest point on the triangles round that vertex, its
 * colour mixed from the triangle's three corners. A target that sits on a source vertex gets that vertex's
 * colour exactly, so a dog that was not rebuilt keeps every painted vertex as painted.
 * Trap: a pose stretches skin, and in the middle of a stretched triangle the nearest VERTEX is some other
 * triangle's (a greyhound's shoulder in Play bow: triangles 10 mm long on an 80 mm dog, and 228 corners of the
 * dark shoulder took the white of a saddle 3 mm away). So a triangle longer than twice the vertices' spacing
 * is looked up by points of its own, laid across it at that spacing.
 * shortcut: "nearest" does not look at which way the surface faces (the spec's COLOUR_NORMAL_TOL_DEG). Where
 * two sheets of a folded dog press together (thigh on belly) the rebuilt seam can take the other sheet's
 * colour; it is the hidden side of a fold. Compare normals when a print shows it.
 * shortcut: only the triangles of the nearest lookup point are tried, not every triangle near the target, so
 * within one spacing of a triangle's edge the neighbour can still be picked. Index the triangles themselves
 * (a BVH) if a print shows a ragged edge to a marking.
 */
export function transferColours(source: TriangleMesh, sourceRgb: Float32Array, targets: Float32Array): Float32Array {
  const { positions, indices } = source;
  const vertexCount = positions.length / 3;
  // Triangles round each vertex.
  const starts = new Uint32Array(vertexCount + 1);
  for (const vertex of indices) starts[vertex + 1]++;
  for (let vertex = 0; vertex < vertexCount; vertex++) starts[vertex + 1] += starts[vertex];
  const fill = starts.slice(0, -1);
  const around = new Uint32Array(indices.length);
  indices.forEach((vertex, corner) => { around[fill[vertex]++] = Math.floor(corner / 3); });

  // A bucket about the vertices' own spacing: a surface's spacing is read from the box's largest face, since
  // the cube root of volume per vertex (right for a solid cloud) is far too coarse for a shell.
  const { min, max } = measureBounds(positions);
  const sides = [max[0] - min[0], max[1] - min[1], max[2] - min[2]].sort((a, b) => b - a);
  const spacing = Math.sqrt((2 * sides[0] * sides[1]) / Math.max(1, vertexCount)) || 1;
  // The lookup points: every vertex, then the points laid across each long triangle (the trap above).
  const laid: number[] = [];
  const laidOn: number[] = [];
  for (let t = 0; t < indices.length; t += 3) {
    const [a, b, c] = [readVertex(positions, indices[t]), readVertex(positions, indices[t + 1]), readVertex(positions, indices[t + 2])];
    const longest = Math.sqrt(Math.max(dot(subtract(b, a), subtract(b, a)), dot(subtract(c, b), subtract(c, b)), dot(subtract(a, c), subtract(a, c))));
    if (longest <= 2 * spacing) continue;
    const steps = Math.ceil(longest / spacing);
    for (let i = 0; i <= steps; i++) {
      for (let j = 0; i + j <= steps; j++) {
        if (Math.max(i, j, steps - i - j) === steps) continue; // a corner: already a lookup point
        laid.push(a[0] + ((b[0] - a[0]) * i + (c[0] - a[0]) * j) / steps, a[1] + ((b[1] - a[1]) * i + (c[1] - a[1]) * j) / steps, a[2] + ((b[2] - a[2]) * i + (c[2] - a[2]) * j) / steps);
        laidOn.push(t / 3);
      }
    }
  }
  const lookup = new Float32Array(positions.length + laid.length);
  lookup.set(positions);
  lookup.set(laid, positions.length);
  const grid = buildPointGrid(lookup, spacing);

  const out = new Float32Array(targets.length);
  for (let at = 0; at < targets.length; at += 3) {
    const p: Vec3 = [targets[at], targets[at + 1], targets[at + 2]];
    const found = findNearest(grid, p[0], p[1], p[2]);
    // A laid point stands for its one triangle; a vertex for the triangles round it.
    const nearest = found < vertexCount ? found : indices[laidOn[found - vertexCount] * 3];
    const [first, end] = found < vertexCount ? [starts[found], starts[found + 1]] : [0, 1];
    let bestSq = Infinity;
    let corners = [nearest, nearest, nearest];
    let shares: Vec3 = [1, 0, 0];
    for (let n = first; n < end; n++) {
      const triangle = found < vertexCount ? around[n] : laidOn[found - vertexCount];
      const tri = [indices[triangle * 3], indices[triangle * 3 + 1], indices[triangle * 3 + 2]];
      const [a, b, c] = [readVertex(positions, tri[0]), readVertex(positions, tri[1]), readVertex(positions, tri[2])];
      const s = nearestOnTriangle(p, a, b, c);
      const distSq = (s[0] * a[0] + s[1] * b[0] + s[2] * c[0] - p[0]) ** 2 + (s[0] * a[1] + s[1] * b[1] + s[2] * c[1] - p[1]) ** 2 + (s[0] * a[2] + s[1] * b[2] + s[2] * c[2] - p[2]) ** 2;
      if (distSq < bestSq) { bestSq = distSq; corners = tri; shares = s; }
    }
    for (let channel = 0; channel < 3; channel++) {
      out[at + channel] = shares[0] * sourceRgb[corners[0] * 3 + channel] + shares[1] * sourceRgb[corners[1] * 3 + channel] + shares[2] * sourceRgb[corners[2] * 3 + channel];
    }
  }
  return out;
}
