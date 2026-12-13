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
  'title.colour.paint': 'Paint by hand',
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

  // The coat: presets, patterns, the Paint tool, and colour in the exported file (DECISIONS D-COLOUR-1).
  'colour.presets': 'Coat',
  'colour.patterns': 'Pattern',
  'colour.noPattern': 'None',
  'colour.patternColours': 'Pattern colours',
  'colour.shuffle': 'Shuffle the pattern',
  'colour.paintNote': 'Every dog is different. Pick the nearest coat and pattern, then paint your dog’s own markings by hand.',
  'paint.paint': 'Paint',
  'paint.look': 'Look',
  'paint.brush': 'Brush',
  'paint.eraser': 'Eraser',
  'paint.pick': 'Pick from the dog',
  'paint.colour': 'Brush colour',
  'paint.recent': 'Recent colours',
  'paint.size': 'Size cm',
  'paint.softness': 'Soft edge',
  'paint.symmetry': 'Paint both sides',
  'paint.undo': 'Undo',
  'paint.redo': 'Redo',
  'paint.clear': 'Clear the paint',
  'paint.view': 'View',
  'view.front': 'Front',
  'view.side': 'Side',
  'view.back': 'Back',
  'view.top': 'Top',
  'paint.hintMouse': 'Drag on the dog to paint. Drag beside it to turn the view; the wheel zooms.',
  'paint.hintTouch': 'One finger paints. Two fingers turn and zoom. Press Look to turn with one finger.',
  'paint.loading': 'Loading the fine model. Painting starts in a moment.',
  'paint.moved': 'This dog was painted on an older model of the breed. The paint was moved to the nearest places on the new one. Check the edges.',
  'phase.colour': 'Colouring the file',
  'format.glb': 'GLB',
  'export.fullColourNote': 'Full colour writes the coat, pattern and paint into the file as a colour at every point. Choose 3MF or GLB; STL has no colour. Ask your print service which one it takes.',
  'result.coloured': 'Colours',
  'result.colouredYes': 'In the file',
  'result.colouredNo': 'Shape only',

  'status.ready': 'Ready',
  'status.working': 'Working',
  'status.step': 'Step',
  'status.loadingDog': 'Loading the dog',
  'status.noDog': 'No dog loaded',
  'status.autosaveFailed': 'Autosave is off in this browser. Press Save to keep your work.',
} as const;

export type StringKey = keyof typeof en;

/** The words of the stages that have them so far (ears and tail, the coat and the Paint tool). The rest of this language arrives with the language menu (the Trap above). */
const zhHant: Partial<Record<StringKey, string>> = {
  'fit.ears': '耳朵',
  'fit.tail': '尾巴',
  'fit.breedsOwn': '原本的',
  'title.colour': '毛色',
  'title.colour.paint': '手繪斑紋',
  'colour.base': '毛色',
  'colour.breedColour': '依犬種',
  'colour.lightness': '明暗',
  'colour.lighterBelly': '腹部較淺',
  'colour.oneMaterial': '這種列印只用一種材料，狗的顏色僅作為上色參考。',
  'colour.presets': '毛色',
  'colour.patterns': '花紋',
  'colour.noPattern': '無',
  'colour.patternColours': '花紋顏色',
  'colour.shuffle': '換一種花紋分佈',
  'colour.paintNote': '每隻狗都不一樣。先選最接近的毛色和花紋，再親手畫上你家狗狗獨有的斑紋。',
  'paint.paint': '上色',
  'paint.look': '轉動視角',
  'paint.brush': '畫筆',
  'paint.eraser': '橡皮擦',
  'paint.pick': '從狗身上取色',
  'paint.colour': '畫筆顏色',
  'paint.recent': '最近用過的顏色',
  'paint.size': '大小 公分',
  'paint.softness': '邊緣柔和',
  'paint.symmetry': '左右同時畫',
  'paint.undo': '復原',
  'paint.redo': '重做',
  'paint.clear': '清除手繪',
  'paint.view': '視角',
  'view.front': '正面',
  'view.side': '側面',
  'view.back': '背面',
  'view.top': '上方',
  'paint.hintMouse': '在狗身上拖曳即可上色。在旁邊拖曳可轉動視角，滾輪可縮放。',
  'paint.hintTouch': '一指上色，兩指轉動和縮放。按「轉動視角」可用一指轉動。',
  'paint.loading': '正在載入精細模型，稍後即可上色。',
  'paint.moved': '這隻狗是在舊版犬種模型上畫的，手繪已移到新模型上最接近的位置。請檢查邊緣。',
  'phase.colour': '正在為檔案上色',
  'format.glb': 'GLB',
  'export.fullColourNote': '全彩會把毛色、花紋和手繪寫進檔案，每個點都有顏色。請選 3MF 或 GLB；STL 沒有顏色。請向列印服務確認接受哪一種。',
  'result.coloured': '顏色',
  'result.colouredYes': '已寫入檔案',
  'result.colouredNo': '僅有形狀',
};

/** As zhHant above. */
const ja: Partial<Record<StringKey, string>> = {
  'fit.ears': '耳',
  'fit.tail': 'しっぽ',
  'fit.breedsOwn': '犬種のまま',
  'title.colour': '毛色',
  'title.colour.paint': '模様を描く',
  'colour.base': '毛色',
  'colour.breedColour': '犬種のまま',
  'colour.lightness': '明るさ',
  'colour.lighterBelly': 'おなかを明るく',
  'colour.oneMaterial': 'この印刷は一つの素材を使います。犬の色は塗装の見本として残ります。',
  'colour.presets': '毛色',
  'colour.patterns': '模様',
  'colour.noPattern': 'なし',
  'colour.patternColours': '模様の色',
  'colour.shuffle': '模様を並べ替える',
  'colour.paintNote': '犬は一頭ずつ違います。近い毛色と模様を選んでから、うちの子だけの模様を手で描きましょう。',
  'paint.paint': '描く',
  'paint.look': '見る',
  'paint.brush': 'ブラシ',
  'paint.eraser': '消しゴム',
  'paint.pick': '犬から色を取る',
  'paint.colour': 'ブラシの色',
  'paint.recent': '最近使った色',
  'paint.size': '大きさ cm',
  'paint.softness': 'ぼかし',
  'paint.symmetry': '左右同時に描く',
  'paint.undo': '元に戻す',
  'paint.redo': 'やり直す',
  'paint.clear': '手描きを消す',
  'paint.view': '視点',
  'view.front': '正面',
  'view.side': '横',
  'view.back': '後ろ',
  'view.top': '上',
  'paint.hintMouse': '犬の上をドラッグして描きます。横をドラッグすると視点が回り、ホイールで拡大します。',
  'paint.hintTouch': '指一本で描き、二本で回転と拡大。「見る」を押すと一本で回せます。',
  'paint.loading': '細かいモデルを読み込んでいます。まもなく描けます。',
  'paint.moved': 'この犬は古い犬種モデルで描かれました。手描きは新しいモデルの最も近い場所に移しました。ふちを確かめてください。',
  'phase.colour': 'ファイルに色を付けています',
  'format.glb': 'GLB',
  'export.fullColourNote': 'フルカラーは毛色、模様、手描きをファイルの各点の色として書き込みます。3MF か GLB を選んでください。STL に色はありません。印刷サービスが受け付ける形式を確かめてください。',
  'result.coloured': '色',
  'result.colouredYes': 'ファイルに入っています',
  'result.colouredNo': '形のみ',
};

/** One catalog per language. Add a language's strings here; a missing one falls back to English. */
const CATALOGS: Record<Locale, Partial<Record<StringKey, string>>> = { en, 'zh-Hant': zhHant, ja };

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
