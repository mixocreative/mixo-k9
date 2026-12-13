// Draws the app's frame around the current stage: a one-row header (wordmark, steps, the primary key) and the 3D
// viewport filling everything under it, with the stage's controls and the status chip floating over the viewport.
// At Gate 0 every stage is a placeholder, so this one view draws them all from the registry.
// The layout (wide or narrow) is CSS only: src/ui/styles/shell.css. Trap: the parts are siblings on purpose, so
// the CSS grid can move the step list from the header (wide) to the bottom dock (narrow) without new markup.
import { useEffect } from 'react';
import { ViewportCanvas } from '../render/ViewportCanvas';
import { useSession } from '../state/sessionStore';
import type { IconName } from '../ui/Icon';
import { Key } from '../ui/Key';
import { t } from '../ui/locale';
import { PrimaryKey } from '../ui/PrimaryKey';
import { Wordmark } from '../ui/Wordmark';
import { goTo } from './goTo';
import { decidePrimary, exitHandle, keysForMove, primaryHandle, rootHandle, stepHandle } from './handles';
import { entryOf, isOpen, MOVES, STEP_ORDER, type Move } from './registry';
import { StageDialog } from './StageDialog';

/** The word on a way-out key: what the running job's stand-in keys do, else the title of where it leads. */
function exitLabel(move: Move): string {
  if (move.reason === 'exportDone') return t('key.placeholderDone');
  if (move.reason === 'exportFailed') return t('key.placeholderFailed');
  if (move.reason === 'cancel') return t('key.cancel');
  return t(entryOf(move.to).titleKey);
}

function exitIcon(move: Move): IconName {
  if (move.reason === 'cancel') return 'close';
  return entryOf(move.to).kind === 'dialog' ? 'open' : 'go';
}

export function Shell() {
  const stage = useSession((session) => session.stage);
  const dialog = useSession((session) => session.dialog);
  const openGates = useSession((session) => session.openGates);

  // Boot has nothing to load before Gate B, so it moves straight on. The check keeps a second run of this
  // effect (StrictMode in development) from asking for a move the registry would refuse.
  useEffect(() => {
    if (useSession.getState().stage === 'boot') goTo('breed', 'restore');
  }, []);

  const entry = entryOf(stage);
  const title = t(entry.titleKey);
  const primary = decidePrimary(stage);
  // The step list belongs to stages; a mode has only its Done, a running job only its Cancel.
  const steps = entry.kind === 'stage' && stage !== 'boot' ? STEP_ORDER.filter((step) => isOpen(step, openGates)) : [];
  // Every other allowed move gets its own key, so no way out exists only in the table.
  const exits = MOVES.filter((move) => move.from === stage && isOpen(move.to, openGates) && keysForMove(move).includes(exitHandle(move)));

  return (
    <div className="shell">
      <header>
        <Wordmark />
      </header>

      {primary && (
        <div className="act">
          <PrimaryKey
            ui={primaryHandle(stage)}
            icon={primary.labelKey === 'key.done' ? 'done' : 'export'}
            label={t(primary.labelKey)}
            onPress={() => goTo(primary.to, primary.reason)}
          />
        </div>
      )}

      <nav className="steps" data-ui="shell.steps" aria-label={t('shell.steps')}>
        {steps.map((step) => (
          <Key
            key={step}
            ui={stepHandle(step)}
            icon="go"
            label={t(entryOf(step).titleKey)}
            current={step === stage}
            onPress={step === stage ? undefined : () => goTo(step, 'user')}
          />
        ))}
      </nav>

      {/* The 3D view: everything under the header. Trap: this <main> and the canvas in it must stay the same
          elements for every stage (only data-ui changes), or a move would throw the scene away and rebuild it. */}
      <main className="viewport" data-ui={rootHandle(stage)}>
        <ViewportCanvas />
      </main>

      <aside className="controls" data-ui={`${stage}.controls`} aria-label={t('shell.controls')}>
        <h1 className="title">{title}</h1>
        <p className="controls-note">{t('placeholder.body')}</p>
        {exits.map((move) => (
          <Key key={exitHandle(move)} ui={exitHandle(move)} icon={exitIcon(move)} label={exitLabel(move)} onPress={() => goTo(move.to, move.reason)} />
        ))}
      </aside>

      <footer className="status" data-ui="shell.status">
        <span className="led" data-state={entry.kind === 'job' ? 'pending' : 'ready'} />
        <span>{t(entry.kind === 'job' ? 'status.working' : 'status.ready')}</span>
        <span className="readout">
          <span className="label">{t('status.step')}</span>
          <span className="value">{title}</span>
        </span>
      </footer>

      {dialog && <StageDialog id={dialog} />}
      {/* Shown only with ?where=1 (shell.css): the id a person can say out loud and grep for. */}
      <p className="where" data-ui="where.stage">{dialog ?? stage}</p>
    </div>
  );
}
