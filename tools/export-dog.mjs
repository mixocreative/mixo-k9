// Exports ONE dog from a .blend with the K9 panel's own code, to any folder, and optionally puts it in the app.
// Why a wrapper: the panel exports only detail.glb; the app also needs the breed's breed.json (default ears,
// tail) and the package step, and a person replacing a dog should not have to know either.
//
//   npm run export:dog -- "French Bulldog"                      -> blender/placeholder/k9_out/french-bulldog/
//   npm run export:dog -- "French Bulldog" --out D:/my-dogs      -> D:/my-dogs/french-bulldog/
//   npm run export:dog -- "French Bulldog" --replace             -> also packaged into breeds/ (the app's dog)
//   --blend <file>   another .blend (default blender/placeholder/dogs.blend)
//   --root <folder>  package into a scratch folder instead of breeds/ (to try --replace safely)
//
// Trap: Blender reads the file ON DISK. Save in Blender first, or the export is of the last save.
// Trap: --replace on a changed mesh (new triangles) deletes the old draft package first. It refuses a breed
// that is approved (`approvedBy` in breeds.json): saved projects depend on an approved breed's triangles.
import { execFileSync } from 'node:child_process';
import { copyFileSync, existsSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';

const BLENDER = process.env.K9_BLENDER ?? 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe';
const ROOT = path.resolve(import.meta.dirname, '..');
const HOME_OUT = path.join(ROOT, 'blender/placeholder/k9_out');
// The Labrador's package id predates the breed ids; every other dog's id is its folder name.
const ID_OF_FOLDER = { labrador: 'labrador-placeholder' };

function readArgs(argv) {
  const args = { dog: null, out: HOME_OUT, blend: path.join(ROOT, 'blender/placeholder/dogs.blend'), replace: false, root: path.join(ROOT, 'breeds') };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--out') args.out = path.resolve(argv[++i]);
    else if (a === '--blend') args.blend = path.resolve(argv[++i]);
    else if (a === '--root') args.root = path.resolve(argv[++i]);
    else if (a === '--replace') args.replace = true;
    else if (!args.dog) args.dog = a;
    else throw new Error(`Unexpected argument "${a}".`);
  }
  if (!args.dog) throw new Error('Name the dog as its collection is named in Blender, e.g. "French Bulldog".');
  return args;
}

/** Runs the K9 panel headless; returns its one-line JSON report. */
function exportWithBlender({ dog, out, blend }) {
  const run = (extra) => execFileSync(BLENDER, ['-b', blend, '--python', path.join(ROOT, 'blender/k9_panel.py'), '--', ...extra],
    { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'], maxBuffer: 64 << 20 });
  let text;
  try { text = run(['--export', dog, '--out', out]); } catch (e) { text = String(e.stdout ?? ''); }
  const line = text.split(/\r?\n/).reverse().find((l) => l.startsWith('{"k9"'));
  if (!line) throw new Error(`Blender printed no K9 report. Is ${BLENDER} there and ${blend} a dogs file?\n${text.slice(-1500)}`);
  return JSON.parse(line);
}

function packageInto(folder, id, title, root) {
  execFileSync(process.execPath, [path.join(ROOT, 'tools/k9/package.ts'), folder, '--id', id, '--title', title, '--root', root],
    { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });
}

/** Packages the export as the app's dog; a new mesh replaces a draft's package. Labrador stays first (the app opens the first breed). */
function replaceInApp(folder, id, root, dogName) {
  const indexPath = path.join(root, 'breeds.json');
  const index = existsSync(indexPath) ? JSON.parse(readFileSync(indexPath, 'utf8')) : {};
  const title = index[id]?.title ?? `${dogName} (draft)`;
  try {
    packageInto(folder, id, title, root);
  } catch (e) {
    const why = `${e.stdout ?? ''}${e.stderr ?? ''}`;
    if (!/topologyRevision changed/.test(why)) throw new Error(`Packaging refused:\n${why}`);
    if (index[id]?.approvedBy) throw new Error(`${id} is approved and its triangles changed: saved projects depend on them. Not replaced.`);
    rmSync(path.join(root, id), { recursive: true, force: true });
    delete index[id];
    writeFileSync(indexPath, JSON.stringify(index, null, 2) + '\n');
    packageInto(folder, id, title, root);
  }
  const after = JSON.parse(readFileSync(indexPath, 'utf8'));
  const first = 'labrador-placeholder';
  if (after[first]) writeFileSync(indexPath, JSON.stringify({ [first]: after[first], ...after }, null, 2) + '\n');
  return title;
}

const args = readArgs(process.argv.slice(2));
const report = exportWithBlender(args);
const entry = report.dogs?.[0];
if (!report.ok || !entry?.file) {
  console.error(`Not exported: ${report.error ?? ''}`);
  for (const p of entry?.problems ?? []) console.error(` - ${p.level} ${p.object ?? ""}: ${p.text} Fix: ${p.fix}`);
  process.exit(1);
}
const folder = path.dirname(entry.file);
const folderName = path.basename(folder);
// breed.json (default ears and tail) comes from the breed builder, not the panel: carry it to a new place.
const homeJson = path.join(HOME_OUT, folderName, 'breed.json');
if (!existsSync(path.join(folder, 'breed.json')) && existsSync(homeJson)) copyFileSync(homeJson, path.join(folder, 'breed.json'));
console.log(`Exported ${entry.breed} -> ${entry.file}`);
for (const p of entry.problems ?? []) console.log(` note (${p.level}) ${p.object ?? ""}: ${p.text}`);

if (args.replace) {
  const id = ID_OF_FOLDER[folderName] ?? folderName;
  const title = replaceInApp(folder, id, args.root, entry.breed);
  console.log(`Packaged as "${title}" (${id}) in ${args.root}. Run npm test before committing.`);
}
