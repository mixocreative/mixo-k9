// Takes the breed's own ear or tail off its skin so a swapped part can stand in (DECISIONS D-PARTS-1, D-PARTS-2):
// finds the skin, drops its faces, and lists the rims of the holes that leaves. Pure.
import type { MeshData } from '../../contracts/meshData';
import { OWN_SKIN_WEIGHT } from '../limits';

/**
 * Input: a mesh and the joint numbers of one chain (an ear's bones, the tail's). Output: 1 for every vertex
 * those bones hold more than OWN_SKIN_WEIGHT of, else 0.
 * shortcut: packages ship no `region.ear-own.*` or `region.tail-own` mask (the manifest's `regions` is empty
 * and a GLB carries no vertex groups but the bones'), so a part's `hides` cannot be read. The chain's own skin
 * weights stand in. Read the mask instead when a package carries one (D-PARTS-2).
 */
export function findOwnSkin(mesh: MeshData, bones: readonly number[]): Uint8Array {
  const own = new Uint8Array(mesh.positions.length / 3);
  for (let vertex = 0; vertex < own.length; vertex++) {
    let [held, total] = [0, 0];
    for (let k = vertex * 4; k < vertex * 4 + 4; k++) {
      total += mesh.weights[k];
      if (bones.includes(mesh.joints[k])) held += mesh.weights[k];
    }
    if (held > total * OWN_SKIN_WEIGHT) own[vertex] = 1;
  }
  return own;
}

export interface OwnSkinCut {
  /** The mesh's triangles without the own skin. */
  indices: Uint32Array;
  /** One list of vertices per hole, in the order that closes it: a cap triangle is (centre, loop[i + 1], loop[i]). */
  loops: number[][];
}

/**
 * Input: a closed mesh's triangles and the vertices to take off. Output: the triangles left (a face goes when
 * all three corners are marked) and the rim of each hole. The positions are not touched.
 * Trap: where two holes touch at one vertex the rim is a figure of eight and no cap closes it. Every face
 * round such a vertex is dropped too, until each rim vertex has one way on.
 */
export function cutOwnSkin(indices: Uint32Array, own: Uint8Array): OwnSkinCut {
  const vertexCount = own.length;
  const dropped = new Uint8Array(indices.length / 3);
  for (let face = 0; face < dropped.length; face++) dropped[face] = own[indices[face * 3]] & own[indices[face * 3 + 1]] & own[indices[face * 3 + 2]];

  for (;;) {
    // A rim edge is an edge of a kept face whose other side was dropped. Only vertices of dropped faces can be on one.
    const touched = new Uint8Array(vertexCount);
    for (let corner = 0; corner < indices.length; corner++) if (dropped[Math.floor(corner / 3)]) touched[indices[corner]] = 1;
    const kept = new Set<number>();
    for (let face = 0; face < dropped.length; face++) {
      if (dropped[face]) continue;
      for (let edge = 0; edge < 3; edge++) {
        const [from, to] = [indices[face * 3 + edge], indices[face * 3 + ((edge + 1) % 3)]];
        if (touched[from] && touched[to]) kept.add(from * vertexCount + to);
      }
    }
    const next = new Map<number, number>();
    const pinched = new Set<number>();
    for (const edge of kept) {
      const [from, to] = [Math.floor(edge / vertexCount), edge % vertexCount];
      if (kept.has(to * vertexCount + from)) continue;
      if (next.has(from)) pinched.add(from);
      next.set(from, to);
    }
    if (pinched.size === 0) {
      const loops: number[][] = [];
      for (const start of next.keys()) {
        const loop: number[] = [];
        for (let at: number | undefined = start; at !== undefined && next.has(at); ) {
          loop.push(at);
          const to: number | undefined = next.get(at);
          next.delete(at);
          at = to;
        }
        if (loop.length >= 3) loops.push(loop);
      }
      return { indices: indices.filter((_, corner) => !dropped[Math.floor(corner / 3)]), loops };
    }
    for (let face = 0; face < dropped.length; face++) {
      if (pinched.has(indices[face * 3]) || pinched.has(indices[face * 3 + 1]) || pinched.has(indices[face * 3 + 2])) dropped[face] = 1;
    }
  }
}
