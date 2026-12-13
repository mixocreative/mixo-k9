// Turns a project into the saved file and back (spec §08 "Saved project", schemas/project.schema.json). Pure.
// Autosave stores the same text, so there is one format to migrate.
import { validateSchema } from '../assets/validateSchema';
import type { ExportFormat, PrintProfile } from '../contracts/exportSnapshot';
import type { CoatPattern } from '../engine/colour/composeCoat';
import { decodePaint, encodePaint, type SavedPaint } from '../engine/colour/paintLayer';
import { VIEW_NAMES } from '../engine/colour/photoProjection';
import { DEFAULT_TARGET_HEIGHT_MM, PHOTO_MAX_CHARS, PROJECT_MAX_BYTES } from '../engine/limits';
import type { PoseDocument } from '../engine/pose/composePose';
import { makeProject, type Project, type ProjectBreed, type ProjectPhoto } from './projectStore';

const SCHEMA_VERSION = '0.1.0';
/** The catalogue kinds a project can swap a part of, and the shape of the reference it stores (`id@version`). */
const PART_KINDS = ['ear', 'tail'];
const ITEM_REF = /^[a-z0-9][a-z0-9-]*@[1-9][0-9]*$/;

/** Why a file did not open. Stable codes; the screen has a sentence for each. */
export type ProjectFileError = 'PROJECT-TOO-BIG' | 'PROJECT-NOT-JSON' | 'PROJECT-SCHEMA' | 'PROJECT-NO-BREED';

/** The file's shape: project.schema.json fixes the outer fields, this fixes what Gate B puts in the open ones. */
interface ProjectFile {
  schemaVersion: string;
  projectId: string;
  appVersion: string;
  breed: ProjectBreed;
  fit?: { proportions?: Record<string, number>; parts?: Record<string, string> };
  colour?: { baseHex?: string | null; base?: string | null; lightness?: number; lighterBelly?: boolean; pattern?: CoatPattern | null; paint?: SavedPaint | null };
  photos?: unknown;
  pose?: PoseDocument;
  myPoses?: { name: string; pose: PoseDocument }[];
  export?: { printProfile?: PrintProfile; format?: ExportFormat; ratio?: number; targetHeightMm?: number };
}

/**
 * Input: a project that has a breed, and the app's version. Output: the file's text.
 * Never saved (spec §08): evaluated geometry, resolved joint angles. Colours are saved as hex and the pose is
 * embedded whole, so the file means the same dog whatever the catalogue becomes.
 */
export function writeProjectFile(project: Project & { breed: ProjectBreed }, appVersion: string): string {
  const { size } = project.export;
  const file: ProjectFile = {
    schemaVersion: SCHEMA_VERSION,
    projectId: project.projectId,
    appVersion,
    breed: project.breed,
    fit: { proportions: project.fit, parts: project.parts },
    // The paint is packed (colour/paintLayer.ts: `k9-paint-1`); a file without `pattern` or `paint` is a dog without them.
    colour: { ...project.colour, paint: project.colour.paint && encodePaint(project.colour.paint) },
    ...(Object.keys(project.photos).length > 0 && { photos: project.photos }),
    ...(project.pose && { pose: project.pose }),
    ...(project.myPoses.length > 0 && { myPoses: project.myPoses }),
    export: {
      ...(project.export.printProfile && { printProfile: project.export.printProfile }),
      format: project.export.format,
      ...(size.kind === 'ratio' ? { ratio: size.oneTo } : { targetHeightMm: size.mm }),
    },
  };
  return `${JSON.stringify(file, null, 2)}\n`;
}

const isNumber = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value);
const isHex = (value: unknown): value is string => typeof value === 'string' && /^#[0-9a-f]{6}$/.test(value);

/** A saved pattern, checked like a catalogue item's (its stencil reaches the engine), or null if it does not fit. */
function readPattern(raw: unknown): CoatPattern | null {
  const pattern = raw as Partial<CoatPattern> | null | undefined;
  if (!pattern || typeof pattern.ref !== 'string' || validateSchema('catalogue-pattern.schema.json#/$defs/stencil', pattern.stencil)) return null;
  const colours = Object.entries(pattern.colours ?? {}).filter((entry): entry is [string, string] => isHex(entry[1]));
  return { ref: pattern.ref, stencil: pattern.stencil!, colours: Object.fromEntries(colours), seed: isNumber(pattern.seed) ? Math.trunc(pattern.seed) : 0 };
}

/**
 * The owner's photos, each checked field by field: a picture is kept only if it is a JPEG data URL of a sane
 * size (it is handed to an <img>, never run), and its numbers are numbers. Added after the first saved files:
 * a file without `photos` has none.
 */
function readPhotos(raw: unknown): Project['photos'] {
  const photos: Project['photos'] = {};
  for (const view of VIEW_NAMES) {
    const photo = (raw as Partial<Record<string, Partial<ProjectPhoto>>> | undefined)?.[view];
    if (!photo || typeof photo.dataUrl !== 'string' || !photo.dataUrl.startsWith('data:image/jpeg;base64,') || photo.dataUrl.length > PHOTO_MAX_CHARS) continue;
    const { place, balance } = photo;
    if (!isNumber(photo.aspect) || photo.aspect <= 0 || !place || ![place.u, place.v, place.height].every(isNumber) || place.height <= 0) continue;
    photos[view] = {
      dataUrl: photo.dataUrl,
      aspect: photo.aspect,
      opacity: isNumber(photo.opacity) ? Math.min(1, Math.max(0, photo.opacity)) : 0.5,
      place: { u: place.u, v: place.v, height: place.height },
      balance: Array.isArray(balance) && balance.length === 3 && balance.every((gain) => isNumber(gain) && gain > 0) ? [balance[0], balance[1], balance[2]] : null,
    };
  }
  return photos;
}

/**
 * Input: the text of a project file (untrusted). Output: the project, or the code of why not.
 * The file is checked against its schema before any field is used, and refused above PROJECT_MAX_BYTES.
 * Fields the schema leaves open are read one by one, so a wrong type falls back to the default instead of
 * reaching the engine.
 * shortcut: no decideProjectLoad yet (spec §08 "Reopening"): the breed's revision is not compared with the
 * live one and no notice is shown; the caller only checks the breed id exists. Schema migrators start at 1.0.0.
 */
export function readProjectFile(text: string): { project: Project & { breed: ProjectBreed } } | { error: ProjectFileError } {
  if (text.length > PROJECT_MAX_BYTES) return { error: 'PROJECT-TOO-BIG' };
  let raw: unknown;
  try { raw = JSON.parse(text); } catch { return { error: 'PROJECT-NOT-JSON' }; }
  if (validateSchema('project.schema.json', raw)) return { error: 'PROJECT-SCHEMA' };
  const file = raw as ProjectFile;
  const defaults = makeProject();

  const proportions = Object.entries(file.fit?.proportions ?? {}).filter((entry): entry is [string, number] => isNumber(entry[1]));
  // Added after the first saved files: a file without `fit.parts` is a dog that wears the breed's own.
  const parts = Object.entries(file.fit?.parts ?? {}).filter((entry): entry is [string, string] => PART_KINDS.includes(entry[0]) && typeof entry[1] === 'string' && ITEM_REF.test(entry[1]));
  const { colour, export: saved } = file;
  const size = isNumber(saved?.ratio) && saved.ratio > 0
    ? { kind: 'ratio' as const, oneTo: saved.ratio }
    : { kind: 'target' as const, dimension: 'height' as const, mm: isNumber(saved?.targetHeightMm) && saved.targetHeightMm > 0 ? saved.targetHeightMm : DEFAULT_TARGET_HEIGHT_MM };
  return {
    project: {
      projectId: file.projectId,
      breed: file.breed,
      fit: Object.fromEntries(proportions),
      parts: Object.fromEntries(parts),
      colour: {
        baseHex: isHex(colour?.baseHex) ? colour.baseHex : null,
        base: typeof colour?.base === 'string' ? colour.base : null,
        lightness: isNumber(colour?.lightness) ? colour.lightness : 0,
        lighterBelly: typeof colour?.lighterBelly === 'boolean' ? colour.lighterBelly : defaults.colour.lighterBelly,
        pattern: readPattern(colour?.pattern),
        paint: decodePaint(colour?.paint),
      },
      photos: readPhotos(file.photos),
      pose: file.pose ?? null,
      // Added with hand posing: a file without `myPoses` has none. The schema has already checked each pose.
      myPoses: (file.myPoses ?? []).map(({ name, pose }) => ({ name, pose })),
      export: {
        printProfile: (['resin', 'fdm', 'fullColour'] as const).find((profile) => profile === saved?.printProfile) ?? null,
        format: (['3mf', 'glb'] as const).find((format) => format === saved?.format) ?? 'stl',
        size,
      },
    },
  };
}
