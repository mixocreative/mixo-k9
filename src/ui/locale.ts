// k9's words: every string the app shows, by key. Views call t(key); no view holds a sentence of its own.
// Engine words never reach the screen (spec §04A): START-HERE's glossary maps screen words to code words.
//
// The language rule itself (detect, any Chinese is Traditional, save only a pick) is the skill's module, copied
// unchanged as locale-base.ts and re-exported here so the app imports one file.
// Trap: the app shows English only until the language menu ships with the zh-Hant and ja catalogs. Do not call
// loadLocale() to set <html lang> before then: a screen reader would read English words as Japanese.
import type { Locale } from './locale-base';

export { LOCALES, loadLocale, localeKey, pickLocale, resolveLocale, saveLocale, type Locale } from './locale-base';

/** The `<app>` part of every localStorage key: `mixok9-locale-v1` (spec §11 "State ownership"). */
export const STORAGE_APP = 'mixok9';

const en = {
  'title.boot': 'Starting',
  'title.breed': 'Breed',
  'title.fit': 'Fit',
  'title.coat': 'Coat',
  'title.colour': 'Colour',
  'title.colour.paint': 'Paint patches',
  'title.collar': 'Collar',
  'title.pose': 'Pose',
  'title.pose.rotate': 'Rotate joints',
  'title.pose.drag': 'Drag paws',
  'title.face': 'Face',
  'title.export.setup': 'Export',
  'title.export.running': 'Exporting',
  'title.export.result': 'Export result',
  'title.project.open': 'Open a project',
  'title.project.recover': 'Recover your work',
  'title.diagnostics': 'Diagnostics',
  'title.dev.assetPreview': 'Asset preview',

  'shell.steps': 'Steps',
  'shell.controls': 'Controls',
  'placeholder.body': 'Placeholder. This part is built in a later gate.',
  'placeholder.viewport': '3D view. The dog appears here from Gate B.',

  'viewport.label': '3D view of the dog',
  'viewport.noWebgl': 'This browser cannot show the 3D view (WebGL is off or missing). Your work is not affected. Open the page in another browser or on another device.',
  'viewport.failed': 'The 3D view could not load. Your work is not affected. Reload the page to try again.',

  'key.export': 'Export',
  'key.exportAgain': 'Export again',
  'key.done': 'Done',
  'key.cancel': 'Cancel',
  'key.close': 'Close',
  'key.placeholderDone': 'Placeholder: export finishes',
  'key.placeholderFailed': 'Placeholder: export fails',

  'status.ready': 'Ready',
  'status.working': 'Working',
  'status.step': 'Step',
} as const;

export type StringKey = keyof typeof en;

/** One catalog per language. Add a language's strings here; a missing one falls back to English. */
const CATALOGS: Record<Locale, Partial<Record<StringKey, string>>> = { en, 'zh-Hant': {}, ja: {} };

/** The string for a key in a language. A string the catalog lacks is shown in English, never as its key. */
export function t(key: StringKey, locale: Locale = 'en'): string {
  return CATALOGS[locale][key] ?? en[key];
}
