// Draws a dialog stage as a modal module over the current stage. Close and Esc both go back to that stage.
// `project.open` has a body of its own (ProjectOpenPanel); the other dialogs are still placeholders.
import { useEffect, useRef } from 'react';
import { useSession } from '../state/sessionStore';
import { Key } from '../ui/Key';
import { t } from '../ui/locale';
import { goTo } from './goTo';
import { closeHandle, rootHandle } from './handles';
import { ProjectOpenPanel } from './ProjectOpenPanel';
import { entryOf, type StageId } from './registry';

export function StageDialog({ id }: { id: StageId }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const close = () => goTo(useSession.getState().stage, 'user');

  // The platform's modal gives the focus trap, the backdrop and Esc. Trap: showModal() on a dialog that is
  // already open throws in older engines, and React's StrictMode runs this effect twice in development.
  useEffect(() => {
    if (!dialog.current?.open) dialog.current?.showModal();
  }, []);

  return (
    <dialog
      ref={dialog}
      className="module"
      data-ui={rootHandle(id)}
      // Esc must go through goTo like every other move, so the browser's own close is stopped.
      onCancel={(event) => { event.preventDefault(); close(); }}
    >
      <h2 className="dialog-title">{t(entryOf(id).titleKey)}</h2>
      <div className="dialog-body">
        {id === 'project.open' ? <ProjectOpenPanel /> : <p>{t('placeholder.body')}</p>}
        <Key ui={closeHandle(id)} icon="close" label={t('key.close')} onPress={close} />
      </div>
    </dialog>
  );
}
