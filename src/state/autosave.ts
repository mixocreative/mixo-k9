// Autosave (R13): writes the project to this browser after every change and gives it back on the next load.
// shortcut: localStorage, one slot, restored without asking. Spec §08 wants IndexedDB keyed by project id and a
// Restore or Discard dialog (`project.recover`); move there when a project can hold paint (too big for
// localStorage) or when two projects can be open. New (the shell's key) is today's Discard.
import { STORAGE_APP } from '../ui/locale';
import { APP_VERSION } from './appVersion';
import { readProjectFile, writeProjectFile } from './projectFile';
import { useProject, type Project, type ProjectBreed } from './projectStore';
import { useSession } from './sessionStore';

const AUTOSAVE_KEY = `${STORAGE_APP}-autosave-v1`;

/** The autosaved project, or null if there is none or it no longer reads. */
export function readAutosave(): (Project & { breed: ProjectBreed }) | null {
  try {
    const text = localStorage.getItem(AUTOSAVE_KEY);
    const read = text ? readProjectFile(text) : null;
    return read && 'project' in read ? read.project : null;
  } catch {
    return null; // storage is blocked (private mode): there is nothing to restore
  }
}

/**
 * Call once at startup, after any restore. Side effect: every project change is written to localStorage.
 * A failed write (quota, private mode) raises the session's notice and never fails silently (spec §08).
 */
export function startAutosave(): void {
  useProject.subscribe((project) => {
    if (!project.breed) return;
    try {
      localStorage.setItem(AUTOSAVE_KEY, writeProjectFile({ ...project, breed: project.breed }, APP_VERSION));
      useSession.setState({ autosaveFailed: false });
    } catch {
      useSession.setState({ autosaveFailed: true });
    }
  });
}
