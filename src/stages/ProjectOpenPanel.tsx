// The body of the `project.open` dialog: open a saved project file, or start a new dog. Both replace the dog on
// screen, and the note says so before either is pressed. An opened file is untrusted input: readProjectFile
// checks it before any field is used, and its text is only ever shown as text.
import { useState } from 'react';
import { useBreeds } from '../state/breedStore';
import { readProjectFile, type ProjectFileError } from '../state/projectFile';
import { newProject, openProject } from '../state/projectStore';
import { chooseBreed } from '../state/startApp';
import { useSession } from '../state/sessionStore';
import { Key } from '../ui/Key';
import { t, tOr } from '../ui/locale';
import { goTo } from './goTo';

export function ProjectOpenPanel() {
  const [error, setError] = useState<ProjectFileError | null>(null);
  const close = (kept: string) => goTo(useSession.getState().stage, 'user', { kept, discarded: 'the dog that was on screen' });

  const openFile = async (file: File | undefined) => {
    if (!file) return;
    const read = readProjectFile(await file.text());
    if ('error' in read) return setError(read.error);
    // Checked before anything changes: a project on a breed the site lacks leaves the current dog alone.
    if (!useBreeds.getState().breeds.some((breed) => breed.id === read.project.breed.id)) return setError('PROJECT-NO-BREED');
    openProject(read.project);
    await chooseBreed(read.project.breed.id);
    close('the opened project');
  };

  return (
    <>
      <p className="note">{t('project.openNote')}</p>
      <label className="file-pick">
        <span>{t('project.choose')}</span>
        <input type="file" data-ui="project.open.file" accept=".json,application/json" onChange={(event) => void openFile(event.target.files?.[0])} />
      </label>
      {error && <p className="note" role="alert" data-ui="project.open.error">{tOr(`project.${error}`, error)}</p>}
      <Key ui="project.open.new" className="danger" icon="new" label={t('key.new')} onPress={() => { newProject(); close('the breed'); }} />
    </>
  );
}
