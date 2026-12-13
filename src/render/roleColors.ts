// Reads a colour role from the palette (CSS variables) for the scene: the one door colours take into src/render/
// (spec §04A "Viewport colours"). The colour-literals guard fails on a colour written anywhere else in here.
// Coat and dog colours are content and do not come through here.

export type Role = '--ink' | '--surface' | '--accent' | '--k9-region' | '--k9-problem' | '--k9-left' | '--k9-right';

/**
 * Output: the role's value as CSS text, ready for a 2D canvas (fillStyle, a gradient stop).
 * Trap: this is the text the palette holds, not a resolved rgb(): a role written with color-mix() comes back as
 * color-mix(...). A canvas reads that; Babylon's Color3.FromHexString does not.
 */
export function readRole(role: Role): string {
  return getComputedStyle(document.documentElement).getPropertyValue(role).trim();
}
