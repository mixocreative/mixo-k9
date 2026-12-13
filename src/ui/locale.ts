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

  'viewport.loading': 'Loading the dog.',
  'viewport.noBreed': 'The dog could not be loaded. Your work is not affected. Check the connection and reload the page.',

  'viewport.label': '3D view of the dog',
  'viewport.noWebgl': 'This browser cannot show the 3D view (WebGL is off or missing). Your work is not affected. Open the page in another browser or on another device.',
  'viewport.failed': 'The 3D view could not load. Your work is not affected. Reload the page to try again.',

  'key.export': 'Export',
  'key.exportAgain': 'Export again',
  'key.done': 'Done',
  'key.cancel': 'Cancel',
  'key.close': 'Close',
  'key.save': 'Save',
  'key.new': 'Start a new dog',
  'key.download': 'Download',

  'breed.pick': 'Pick the breed closest to your dog.',

  // Fit sliders, by fit control id (schemas/look-<ver>.json). A control with no string here shows its id.
  'fitControl.fit.build': 'Build',
  'fitControl.fit.body-length': 'Body length',
  'fitControl.fit.leg-length': 'Leg length',
  'fitControl.fit.muzzle-length': 'Muzzle length',
  'fit.shoulderHeight': 'Shoulder height',
  // The ear and tail parts (D-PARTS-1). The parts' own names come from their catalogue files.
  'fit.ears': 'Ears',
  'fit.tail': 'Tail',
  'fit.breedsOwn': 'Breed\'s own',
  'unit.cm': 'cm',
  'unit.mm': 'mm',

  'colour.base': 'Coat colour',
  'colour.breedColour': 'As the breed',
  'colour.lightness': 'Lightness',
  'colour.lighterBelly': 'Lighter belly',
  'colour.oneMaterial': 'This print uses one material. Dog colours stay as a painting guide.',

  'pose.presets': 'Pose',
  // Pose sliders, by control id (src/engine/pose/rigControls.ts).
  'control.headTurn': 'Head turn',
  'control.tailLift': 'Tail',
  'control.earLift': 'Ears',
  'control.jawOpen': 'Jaw',

  'export.printWith': 'Print with',
  'profile.resin': 'Resin',
  'profile.fdm': 'Filament (FDM)',
  'profile.fullColour': 'Full colour',
  'export.fullColourNote': 'Full colour files are not built yet. This exports the shape only.',
  'export.format': 'File',
  'format.stl': 'STL',
  'format.3mf': '3MF',
  'export.size': 'Size',
  'size.height': 'Height',
  'size.ratio': 'Scale',
  'size.oneTo': '1 :',

  'phase.read': 'Reading the model',
  'phase.shape': 'Shaping the dog',
  'phase.write': 'Writing the file',
  'phase.check': 'Checking the solid',
  'phase.rebuild': 'Rebuilding as one solid',

  'result.printable': 'Printable',
  'result.failed': 'Failed',
  'result.printableLine': 'A valid solid. How it prints depends on your printer.',
  'result.failedLine': 'The file is not a valid solid, so there is nothing to download. Your dog is unchanged.',
  'result.size': 'Width, height, length',
  'result.rebuilt': 'Rebuilt at',
  'result.rebuiltNote': 'This pose folds the dog into itself, so it was rebuilt as one solid. Detail finer than this is smoothed.',
  // Why an export Failed, by solid check code (src/engine/export/decideExportLabel.ts), each with what to do.
  'solid.SOLID-NONFINITE': 'The shape has a broken point. Open Fit and move the sliders nearer the middle, then export again.',
  'solid.SOLID-DEGENERATE': 'The shape has a triangle squeezed flat. Open Fit or Pose and ease the sliders, then export again.',
  'solid.SOLID-OPEN': 'The surface has a hole. Open Pose, pick another pose, then export again.',
  'solid.SOLID-EDGE': 'Three surfaces meet at one edge. Open Pose, pick another pose, then export again.',
  'solid.SOLID-WINDING': 'Part of the surface faces inward. Open Pose, pick another pose, then export again.',
  'solid.SOLID-SELFINT': 'The skin passes through itself in this pose. Open Pose and pick Stand or ease the sliders, then export again.',
  'solid.SOLID-VOLUME': 'The shape is inside out. Open Fit and move the sliders nearer the middle, then export again.',
  'solid.SOLID-PARTS': 'The dog came out in more than one piece. Open Pose, pick another pose, then export again.',
  'error.EXPORT-SIZE': 'That size cannot be made. Open Export, set a size above zero, then export again.',
  'error.EXPORT-ERROR': 'The export stopped on an error. Your dog is unchanged. Press Export again.',
  'error.EXPORT-LOAD': 'The detailed model could not be loaded. Your dog is unchanged. Check the connection and press Export again.',

  'project.choose': 'Choose a project file',
  'project.openNote': 'Opening a file, or starting a new dog, replaces the dog on screen. Close this and press Save first to keep it.',
  'project.PROJECT-TOO-BIG': 'That file is too large to be a project. Nothing was changed. Choose another file.',
  'project.PROJECT-NOT-JSON': 'That file is not a project. Nothing was changed. Choose another file.',
  'project.PROJECT-SCHEMA': 'That file is not a project this version can read. Nothing was changed. Choose another file.',
  'project.PROJECT-NO-BREED': 'That project uses a breed this site does not have. Nothing was changed. Choose another file.',

  'status.ready': 'Ready',
  'status.working': 'Working',
  'status.step': 'Step',
  'status.loadingDog': 'Loading the dog',
  'status.noDog': 'No dog loaded',
  'status.autosaveFailed': 'Autosave is off in this browser. Press Save to keep your work.',
} as const;

export type StringKey = keyof typeof en;

/** One catalog per language. Add a language's strings here; a missing one falls back to English. */
const CATALOGS: Record<Locale, Partial<Record<StringKey, string>>> = {
  en,
  'zh-Hant': { 'fit.ears': '耳朵', 'fit.tail': '尾巴', 'fit.breedsOwn': '原本的' },
  ja: { 'fit.ears': '耳', 'fit.tail': 'しっぽ', 'fit.breedsOwn': '犬種のまま' },
};

/** The string for a key in a language. A string the catalog lacks is shown in English, never as its key. */
export function t(key: StringKey, locale: Locale = 'en'): string {
  return CATALOGS[locale][key] ?? en[key];
}

/**
 * The string for a key built from data (a fit control id, a check code), or `fallback` if there is none.
 * Use it only for such keys: a key written in a view goes through t(), which the compiler checks.
 */
export function tOr(key: string, fallback: string, locale: Locale = 'en'): string {
  const catalog: Partial<Record<string, string>> = CATALOGS[locale];
  return catalog[key] ?? (en as Partial<Record<string, string>>)[key] ?? fallback;
}

/** A catalogue item's name in a language (its file's `name`), in English if the item has none in it. */
export function itemName(name: { en: string } & Partial<Record<Locale, string>>, locale: Locale = 'en'): string {
  return name[locale] ?? name.en;
}
