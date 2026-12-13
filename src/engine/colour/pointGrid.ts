// A grid of buckets over a cloud of points, for "which point is nearest to here". Shared by the paint that
// moves to a new model (paintLayer.ts), the mirrored brush and the colour transfer of the export.
// Pure. Units are whatever the points are in.

export interface PointGrid {
  points: Float32Array;
  cell: number;
  min: [number, number, number];
  dims: [number, number, number];
  /** Bucket b holds items[starts[b] … starts[b + 1]). */
  starts: Uint32Array;
  items: Uint32Array;
}

/** Input: x, y, z per point, and the bucket's side (about the spacing of the points is right). */
export function buildPointGrid(points: Float32Array, cell: number): PointGrid {
  const count = points.length / 3;
  const min: [number, number, number] = [Infinity, Infinity, Infinity];
  const max = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < points.length; i++) {
    if (points[i] < min[i % 3]) min[i % 3] = points[i];
    if (points[i] > max[i % 3]) max[i % 3] = points[i];
  }
  const dims = [0, 1, 2].map((axis) => (count ? Math.floor((max[axis] - min[axis]) / cell) + 1 : 1)) as [number, number, number];
  const bucketOf = (point: number) =>
    Math.floor((points[point * 3] - min[0]) / cell) + dims[0] * (Math.floor((points[point * 3 + 1] - min[1]) / cell) + dims[1] * Math.floor((points[point * 3 + 2] - min[2]) / cell));
  const starts = new Uint32Array(dims[0] * dims[1] * dims[2] + 1);
  for (let point = 0; point < count; point++) starts[bucketOf(point) + 1]++;
  for (let bucket = 0; bucket < starts.length - 1; bucket++) starts[bucket + 1] += starts[bucket];
  const fill = starts.slice(0, -1);
  const items = new Uint32Array(count);
  for (let point = 0; point < count; point++) items[fill[bucketOf(point)]++] = point;
  return { points, cell, min, dims, starts, items };
}

/**
 * The point nearest to (x, y, z), or −1 if none lies within `reach`. Searches shell after shell of buckets
 * round the place and stops once a shell is farther than the best found.
 */
export function findNearest(grid: PointGrid, x: number, y: number, z: number, reach = Infinity): number {
  const { points, cell, min, dims, starts, items } = grid;
  if (items.length === 0) return -1;
  const centre = [Math.floor((x - min[0]) / cell), Math.floor((y - min[1]) / cell), Math.floor((z - min[2]) / cell)];
  // How far outside the grid the place is, in buckets: shells nearer than that hold nothing.
  const outside = Math.max(...centre.map((c, axis) => Math.max(0, -c, c - dims[axis] + 1)));
  const lastShell = Math.max(...centre.map((c, axis) => Math.max(c, dims[axis] - 1 - c)));
  let [best, bestSq] = [-1, reach * reach];
  for (let shell = outside; shell <= lastShell; shell++) {
    // Every point of this shell is at least (shell − 1) buckets away.
    if (shell > 0 && ((shell - 1) * cell) ** 2 > bestSq) break;
    const [x0, x1] = [Math.max(0, centre[0] - shell), Math.min(dims[0] - 1, centre[0] + shell)];
    const [y0, y1] = [Math.max(0, centre[1] - shell), Math.min(dims[1] - 1, centre[1] + shell)];
    const [z0, z1] = [Math.max(0, centre[2] - shell), Math.min(dims[2] - 1, centre[2] + shell)];
    for (let cz = z0; cz <= z1; cz++) {
      for (let cy = y0; cy <= y1; cy++) {
        const onFace = Math.abs(cz - centre[2]) === shell || Math.abs(cy - centre[1]) === shell;
        for (let cx = x0; cx <= x1; cx++) {
          // Inside the shell's box only the buckets on its two X faces are new.
          if (!onFace && Math.abs(cx - centre[0]) !== shell) continue;
          const bucket = cx + dims[0] * (cy + dims[1] * cz);
          for (let n = starts[bucket]; n < starts[bucket + 1]; n++) {
            const at = items[n] * 3;
            const distSq = (points[at] - x) ** 2 + (points[at + 1] - y) ** 2 + (points[at + 2] - z) ** 2;
            if (distSq < bestSq) [best, bestSq] = [items[n], distSq];
          }
        }
      }
    }
  }
  return best;
}
