// A linear map between vertex sets: child[i] = sum of weights * parent[cols]. Positions, colours and skin weights
// all go through the same map, so the cage ships once and every per-vertex channel is smoothed the same way.

/** CSR layout: row i holds offsets[i]..offsets[i+1] entries of cols/weights. */
export interface SparseMap {
  inputCount: number;
  offsets: Uint32Array;
  cols: Uint32Array;
  weights: Float64Array;
}

export type Row = Map<number, number>;

/** Adds `weight` for parent `col` into a row under construction. */
export function addWeight(row: Row, col: number, weight: number): void {
  row.set(col, (row.get(col) ?? 0) + weight);
}

export function mapFromRows(rows: Row[], inputCount: number): SparseMap {
  const offsets = new Uint32Array(rows.length + 1);
  rows.forEach((row, i) => (offsets[i + 1] = offsets[i] + row.size));
  const cols = new Uint32Array(offsets[rows.length]);
  const weights = new Float64Array(offsets[rows.length]);
  rows.forEach((row, i) => {
    let at = offsets[i];
    for (const [col, weight] of row) {
      cols[at] = col;
      weights[at++] = weight;
    }
  });
  return { inputCount, offsets, cols, weights };
}

export const mapRowCount = (map: SparseMap): number => map.offsets.length - 1;

/** Input: `data` with `stride` floats per parent vertex. Output: the same channel on the child vertices (Float64). */
export function applyMap(map: SparseMap, data: ArrayLike<number>, stride: number): Float64Array {
  if (data.length !== map.inputCount * stride) throw new Error(`applyMap: ${data.length} values for ${map.inputCount} vertices x ${stride}.`);
  const out = new Float64Array(mapRowCount(map) * stride);
  for (let row = 0; row < mapRowCount(map); row++) {
    for (let at = map.offsets[row]; at < map.offsets[row + 1]; at++) {
      const [from, weight] = [map.cols[at] * stride, map.weights[at]];
      for (let c = 0; c < stride; c++) out[row * stride + c] += weight * data[from + c];
    }
  }
  return out;
}

/** The map that does `first` then `second` in one go (rows of `second` expressed over the inputs of `first`). */
export function composeMaps(first: SparseMap, second: SparseMap): SparseMap {
  if (second.inputCount !== mapRowCount(first)) throw new Error('composeMaps: the maps do not chain.');
  const rows: Row[] = [];
  for (let r = 0; r < mapRowCount(second); r++) {
    const row: Row = new Map();
    for (let a = second.offsets[r]; a < second.offsets[r + 1]; a++) {
      const mid = second.cols[a];
      for (let b = first.offsets[mid]; b < first.offsets[mid + 1]; b++) addWeight(row, first.cols[b], second.weights[a] * first.weights[b]);
    }
    rows.push(row);
  }
  return mapFromRows(rows, first.inputCount);
}
