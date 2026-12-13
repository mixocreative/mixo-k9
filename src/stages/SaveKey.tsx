// The Save key: downloads the project as a file (R13). It is offered on every stage that has controls.
// The file is the same text autosave keeps (src/state/projectFile.ts).
import { APP_VERSION } from '../state/appVersion';
import { writeProjectFile } from '../state/projectFile';
import { useProject } from '../state/projectStore';
import { downloadFile } from '../ui/downloadFile';
import { Key } from '../ui/Key';
import { t } from '../ui/locale';

/** The name of every saved project file. One name: the browser numbers repeats itself. */
const PROJECT_FILE_NAME = 'mixok9-project.json';

export function SaveKey() {
  const breed = useProject((project) => project.breed);
  // No breed yet means nothing has loaded: there is no project to save.
  if (!breed) return null;
  const save = () => downloadFile(PROJECT_FILE_NAME, writeProjectFile({ ...useProject.getState(), breed }, APP_VERSION), 'application/json');
  return <Key ui="shell.save" icon="export" label={t('key.save')} onPress={save} />;
}
