// The closed shells a dog may carry apart from its body (DECISIONS D-BASE-2, D-FACE-1): an explicit allowlist,
// each with its reason, so a "one piece" rule counts them by name instead of being loosened. Pure.
import type { MeshData } from '../../contracts/meshData';
import { findOwnSkin } from '../parts/cutOwnSkin';

/** A shell is allowed when every one of its vertices is held by the bones its row names. */
export const SEPARATE_SHELLS: readonly { bones: RegExp; why: string }[] = [
  { bones: /^eye\.[LR]$/, why: 'eyeball: a quad sphere turning in the eye socket, overlapping it (D-FACE-1); the export union makes it one solid' },
  // One row per side: a shell held half by the left chain and half by the right is not an ear.
  { bones: /^ear\.0[1-3]\.L$/, why: 'own ear (D-EAR-3): a closed piece sunk into the crown, skinned to its ear chain; the export union makes it one solid' },
  { bones: /^ear\.0[1-3]\.R$/, why: 'own ear (D-EAR-3): a closed piece sunk into the crown, skinned to its ear chain; the export union makes it one solid' },
  { bones: /^tongue\.0[1-4]$/, why: 'tongue: a shell on the mouth cavity floor (D-FACE-1); the export union makes it one solid' },
];

/**
 * Input: a breed mesh. Output: how many of its connected pieces are allowed shells (SEPARATE_SHELLS), so a
 * check expects 1 + that many parts. A piece held by no listed bones counts as not allowed.
 * Trap: by skin, not by size or place. A shell skinned to any bone no row names (the jaw, a leg) still fails
 * the one-piece rule, as it must. An ear shell is allowed only because the breed's own ears are closed pieces (D-EAR-3);
 * a part ear is welded to its socket ring and is no separate piece, so a torn-off one is the body's own fault, not this rule's.
 */
export function countAllowedShells(mesh: MeshData): number {
  const vertexCount = mesh.positions.length / 3;
  const parent = Uint32Array.from({ length: vertexCount }, (_, i) => i);
  const root = (v: number): number => {
    while (parent[v] !== v) v = parent[v] = parent[parent[v]];
    return v;
  };
  for (let t = 0; t < mesh.indices.length; t += 3) {
    parent[root(mesh.indices[t + 1])] = root(mesh.indices[t]);
    parent[root(mesh.indices[t + 2])] = root(mesh.indices[t]);
  }
  const held = SEPARATE_SHELLS.map((shell) => findOwnSkin(mesh, mesh.skeleton.names.flatMap((name, joint) => (shell.bones.test(name) ? [joint] : []))));
  // Per piece: which rows hold every one of its vertices (a bit per row), cleared by any vertex a row misses.
  const rows = new Map<number, number>();
  for (const v of new Set(mesh.indices)) {
    const mask = held.reduce((bits, own, row) => bits | (own[v] << row), 0);
    const r = root(v);
    rows.set(r, (rows.get(r) ?? mask) & mask);
  }
  return [...rows.values()].filter((bits) => bits !== 0).length;
}
