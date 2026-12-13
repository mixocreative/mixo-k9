// Draws the one main action of a view: the signal-red key. One per view (spec §04A).
// Trap: this is the only file that may write the `primary` class, and only the shell may draw it; the
// one-primary guard fails on a second of either. A stage that needs a main action changes decidePrimary.
import { Key, type KeyProps } from './Key';

export function PrimaryKey(props: Omit<KeyProps, 'className' | 'current' | 'pressed'>) {
  return <Key {...props} className="primary" />;
}
