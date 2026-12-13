// Draws the app's frame around the current stage: a one-row header (wordmark, steps, the primary key) and the 3D
// viewport filling everything under it, with the stage's controls and the status chip floating over the viewport.
// A stage with controls of its own names its panel in PANELS below; the rest are still placeholders.
// The layout (wide or narrow) is CSS only: src/ui/styles/shell.css. Trap: the parts are siblings on purpose, so
// the CSS grid can move the step list from the header (wide) to the bottom dock (narrow) without new markup.
import { useEffect, type ComponentType } from 'react';
import { ViewportCanvas } from '../render/ViewportCanvas';
import { useBreeds } from '../state/breedStore';
import { useSession } from '../state/sessionStore';
import { startApp } from '../state/startApp';
import type { IconName } from '../ui/Icon';
import { Key } from '../ui/Key';
import { t } from '../ui/locale';
import { PrimaryKey } from '../ui/PrimaryKey';
import { Wordmark } from '../ui/Wordmark';
import { BreedPanel } from './BreedPanel';
import { ColourPanel } from './colour/ColourPanel';
import { PaintPanel } from './colour/PaintPanel';
import { ExportResultPanel } from './ExportResultPanel';
import { ExportRunningPanel } from './ExportRunningPanel';
import { ExportSetupPanel } from './ExportSetupPanel';
import { FitPanel } from './FitPanel';
import { goTo } from './goTo';
import { decidePrimary, exitHandle, keysForMove, primaryHandle, rootHandle, stepHandle } from './handles';
import { PosePanel } from './pose/PosePanel';
import { DragPawsPanel, RotateJointsPanel } from './pose/PoseToolsPanel';
import { entryOf, isOpen, MOVES, STEP_ORDER, type Move, type StageId } from './registry';
import { SaveKey } from './SaveKey';
import { StageDialog } from './StageDialog';

/** The controls each built stage draws in the panel. A stage not listed shows the placeholder line. */
const PANELS: Partial<Record<StageId, ComponentType>> = {
  'breed': BreedPanel,
  'fit': FitPanel,
  'colour': ColourPanel,
  'colour.paint': PaintPanel,
  'pose': PosePanel,
  'pose.rotate': RotateJointsPanel,
  'pose.drag': DragPawsPanel,
  'export.setup': ExportSetupPanel,
  'export.running': ExportRunningPanel,
  'export.result': ExportResultPanel,
};

/** The word on a way-out key: Cancel for the running job, else the title of where it leads. */
function exitLabel(move: Move): string {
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

  const breedStatus = useBreeds((breeds) => breeds.status);
  const autosaveFailed = useSession((session) => session.autosaveFailed);

  // Boot moves straight on and the data loads behind the first stage: the breed list, the autosaved project,
  // the dog (startApp runs once however often this effect does). The check keeps a second run of this effect
  // (StrictMode in development) from asking for a move the registry would refuse.
  useEffect(() => {
    if (useSession.getState().stage === 'boot') goTo('breed', 'restore');
    void startApp();
  }, []);

  const entry = entryOf(stage);
  const title = t(entry.titleKey);
  const primary = decidePrimary(stage);
  // The step list belongs to stages; a mode has only its Done, a running job only its Cancel.
  const steps = entry.kind === 'stage' && stage !== 'boot' ? STEP_ORDER.filter((step) => isOpen(step, openGates)) : [];
  // Every other allowed move gets its own key, so no way out exists only in the table.
  const exits = MOVES.filter((move) => move.from === stage && isOpen(move.to, openGates) && keysForMove(move).includes(exitHandle(move)));
  const Panel = PANELS[stage];
  const working = entry.kind === 'job' || breedStatus === 'loading';
  const statusKey = entry.kind === 'job' ? 'status.working' : breedStatus === 'loading' ? 'status.loadingDog' : breedStatus === 'failed' ? 'status.noDog' : 'status.ready';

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
        {Panel ? <Panel /> : <p className="controls-note">{t('placeholder.body')}</p>}
        <div className="controls-exits">
          {entry.kind !== 'job' && <SaveKey />}
          {exits.map((move) => (
            <Key key={exitHandle(move)} ui={exitHandle(move)} icon={exitIcon(move)} label={exitLabel(move)} onPress={() => goTo(move.to, move.reason)} />
          ))}
        </div>
      </aside>

      <footer className="status" data-ui="shell.status">
        <span className="led" data-state={working ? 'pending' : breedStatus === 'failed' ? 'failed' : 'ready'} />
        <span data-ui="shell.status.word">{t(statusKey)}</span>
        {autosaveFailed && <span data-ui="shell.status.autosave">{t('status.autosaveFailed')}</span>}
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
