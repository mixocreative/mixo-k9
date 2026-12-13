// Draws one of the small key icons. Every key carries an icon beside its word (the Industrial look).
// Icons are drawn in currentColor, so a key's state rule that sets the word's colour sets the icon's too.

/** 16 x 16 paths. Add an icon here; never inline an <svg> in a view. */
const ICONS = {
  go: 'M6 3l5 5-5 5-1.4-1.4L8.2 8 4.6 4.4z',
  done: 'M6.5 12L2.5 8l1.4-1.4 2.6 2.6 5.6-5.6L13.5 5z',
  export: 'M7 2h2v6.2l2.3-2.3 1.4 1.4L8 12 3.3 7.3l1.4-1.4L7 8.2zM3 13h10v1.5H3z',
  open: 'M2 3h12v10H2zM3.5 6v5.5h9V6z',
  new: 'M7 3h2v4h4v2H9v4H7V9H3V7h4z',
  close: 'M4.4 3L8 6.6 11.6 3 13 4.4 9.4 8l3.6 3.6-1.4 1.4L8 9.4 4.4 13 3 11.6 6.6 8 3 4.4z',
} as const;

export type IconName = keyof typeof ICONS;

export function Icon({ name }: { name: IconName }) {
  return (
    <svg viewBox="0 0 16 16" aria-hidden="true" focusable="false">
      <path fillRule="evenodd" d={ICONS[name]} />
    </svg>
  );
}
