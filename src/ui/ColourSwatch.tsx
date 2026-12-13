// Draws one colour to pick: a square of the colour itself, with the strong hairline border and the accent ring
// when chosen (spec §04A). The one component that may set a style inline: a dog colour is content, not a role,
// so it arrives as --swatch (the colour-literals guard allows this file by name and no other).

export interface ColourSwatchProps {
  /** The data-ui handle. */
  ui: string;
  /** sRGB hex of the colour shown. */
  hex: string;
  /** The colour's name: read out, and shown as the hover hint. */
  name: string;
  chosen: boolean;
  onPress: () => void;
}

export function ColourSwatch({ ui, hex, name, chosen, onPress }: ColourSwatchProps) {
  return (
    <button type="button" className="swatch" data-ui={ui} aria-label={name} title={name} aria-pressed={chosen} style={{ '--swatch': hex } as React.CSSProperties} onClick={onPress} />
  );
}
