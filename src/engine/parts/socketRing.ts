// Seats a v2 ear or tail part on its socket ring (DECISIONS D-PARTS-3): finds the part's open root ring, pairs
// it vertex for vertex with the rim the body's socket patch leaves, so the part's ring can take the body's
// posed positions. Pure.
// Why copying positions is the whole weld: the STL reader welds by position, so a ring whose positions are
// exact copies of the body's closes the seam with no index remap and no union (the same trick as the caps).

/**
 * Input: an open mesh's triangles. Output: each boundary loop (an edge with no face on its other side), in the
 * order its own faces run along it. A closed mesh has none.
 * Trap: a vertex where two loops touch (a figure of eight) is walked into whichever loop reaches it first;
 * a part root is one clean ring, so matchRing refuses anything else.
 */
export function findOpenRims(indices: Uint32Array): number[][] {
  const edges = new Set<string>();
  for (let t = 0; t < indices.length; t += 3) for (let e = 0; e < 3; e++) edges.add(`${indices[t + e]},${indices[t + ((e + 1) % 3)]}`);
  const next = new Map<number, number>();
  for (const edge of edges) {
    const [from, to] = edge.split(',').map(Number);
    if (!edges.has(`${to},${from}`)) next.set(from, to);
  }
  const rims: number[][] = [];
  for (const start of [...next.keys()]) {
    const rim: number[] = [];
    for (let at: number | undefined = start; at !== undefined && next.has(at); ) {
      rim.push(at);
      const to: number | undefined = next.get(at);
      next.delete(at);
      at = to;
    }
    if (rim.length >= 3) rims.push(rim);
  }
  return rims;
}

/**
 * Input: the body's socket rim (cutOwnSkin's loop order, vertex numbers into `bodyPositions`) and the part's
 * open root rim (findOpenRims' order, into `partPositions`), both already in the same space. Output: pairs
 * [bodyVertex, partVertex] for every ring slot, or null if the rings differ in count.
 * The part's rim runs the other way round from the body's (two faces that share an edge walk it in opposite
 * directions), so slot i of the body meets slot (s - i) of the part; s is the turn that puts them nearest.
 * shortcut: the order comes from position, not from the `k9_socket_slot` attribute (the GLB export carries no
 * point attributes but `_REGION_*`). A part fitted a quarter-turn off would seat twisted; read the slot when the
 * export carries it.
 */
export function matchRing(bodyRim: readonly number[], bodyPositions: Float32Array, partRim: readonly number[], partPositions: Float32Array): [number, number][] | null {
  const n = bodyRim.length;
  if (n === 0 || partRim.length !== n) return null;
  const gap = (body: number, part: number) =>
    [0, 1, 2].reduce((sum, axis) => sum + (bodyPositions[body * 3 + axis] - partPositions[part * 3 + axis]) ** 2, 0);
  let [best, bestSum] = [0, Infinity];
  for (let s = 0; s < n; s++) {
    let sum = 0;
    for (let i = 0; i < n; i++) sum += gap(bodyRim[i], partRim[(((s - i) % n) + n) % n]);
    if (sum < bestSum) [best, bestSum] = [s, sum];
  }
  return bodyRim.map((body, i) => [body, partRim[(((best - i) % n) + n) % n]]);
}

/** Input: posed part positions, the seat pairs, the posed body positions. Side effect: each paired part vertex takes its body vertex's position, exactly. */
export function seatRing(partPositions: Float32Array, pairs: readonly (readonly [number, number])[], bodyPositions: ArrayLike<number>): void {
  for (const [body, part] of pairs) for (let axis = 0; axis < 3; axis++) partPositions[part * 3 + axis] = bodyPositions[body * 3 + axis];
}
