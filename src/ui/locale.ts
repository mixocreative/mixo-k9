// k9's words: every string the app shows, by key. Views call t(key); no view holds a sentence of its own.
// Engine words never reach the screen (spec §04A): START-HERE's glossary maps screen words to code words.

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

/** The string for a key. */
export const t = (key: StringKey): string => en[key];
