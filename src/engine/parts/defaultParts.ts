// Which ear and tail a dog wears after its breed changes: one rule, no state. A breed's manifest may name the
// parts it starts with (`defaultParts`: a French Bulldog starts with erect ears, not the base mesh's drop ears).

/** Catalogue kind (`ear`, `tail`) to the part's `id@version`. A kind not listed wears the breed's own. */
export type PartChoices = Readonly<Record<string, string>>;

/**
 * Input: the project's parts, the default parts of the breed it was on and of the breed it goes to.
 * Output: the parts after the switch. A kind still on the old breed's default follows the new breed's;
 * a kind the person changed carries over (spec §04B "Breed switch").
 * Trap: "Breed's own" is the absence of a kind, so it counts as changed only on a breed that HAS a default
 * for that kind. On a breed without one, own is the default and follows the next breed.
 */
export function carryParts(parts: PartChoices, was: PartChoices, next: PartChoices): Record<string, string> {
  const carried: Record<string, string> = {};
  for (const kind of new Set([...Object.keys(parts), ...Object.keys(was), ...Object.keys(next)])) {
    const ref = parts[kind] === was[kind] ? next[kind] : parts[kind];
    if (ref) carried[kind] = ref;
  }
  return carried;
}
