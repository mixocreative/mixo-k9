// Draws a key: an icon and a word, with its data-ui handle. Use it for every command; the look comes from the
// stylesheets. For the one main action of a view use PrimaryKey, which only the shell draws.
import { Icon, type IconName } from './Icon';

export interface KeyProps {
  /** The data-ui handle: `<stageId>.<part>`, unique, never derived from the label. */
  ui: string;
  icon: IconName;
  label: string;
  /** Left out for the current item of a list: the key stays, shown as chosen, and does nothing. */
  onPress?: () => void;
  /** The item the person is on (a step in the step list). */
  current?: boolean;
  /** A choice among several (a preset, a profile): true for the chosen one, false for the others. */
  pressed?: boolean;
  className?: string;
}

export function Key({ ui, icon, label, onPress, current, pressed, className }: KeyProps) {
  const classes = [className, current && 'active'].filter(Boolean).join(' ') || undefined;
  return (
    <button type="button" data-ui={ui} className={classes} aria-current={current ? 'step' : undefined} aria-pressed={pressed} onClick={onPress}>
      <Icon name={icon} />
      <span>{label}</span>
    </button>
  );
}
