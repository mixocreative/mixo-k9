// Holds the project: everything a person chose about their dog (spec §11 "State ownership"). Saved in the
// project file and the autosave; reset by New or Open.
// The UI changes it only through the commands below (spec §08A), never with setState.
// debt: no undo history yet (R14). Each command is already the unit an undo step will be; add `history` around
// `commit` when it ships.
import { create } from 'zustand';
import type { ExportSettings } from '../contracts/exportSnapshot';
import type { Coat, CoatPattern } from '../engine/colour/composeCoat';
import type { PaintLayer } from '../engine/colour/paintLayer';
import type { PhotoPlace, ViewName } from '../engine/colour/photoProjection';
import { DEFAULT_TARGET_HEIGHT_MM } from '../engine/limits';
import { carryParts, type PartChoices } from '../engine/parts/defaultParts';
import { POSE_VERSIONS, type PoseDocument } from '../engine/pose/composePose';

/** The breed a project is on, with the revisions it was last saved against (spec §08 "Saved project"). */
export interface ProjectBreed { id: string; assetRevision: string; topologyRevision: string; rigVersion: string; lookVersion: string }

export interface ProjectColour extends Coat {
  /** The catalogue swatch `baseHex` came from, as `id@version`, or null. The hex is what counts (spec §01 rule 5). */
  base: string | null;
}

/**
 * A photo the owner added of their own dog, for one view (spec §04B). It lives in the project and nowhere else:
 * never sent to a server. `dataUrl` is the picture scaled down (a JPEG data URL), `aspect` its width / height.
 */
export interface ProjectPhoto {
  dataUrl: string;
  aspect: number;
  /** How strongly it is drawn over the dog, 0…1. */
  opacity: number;
  /** Where it sits on the dog (engine/colour/photoProjection.ts). */
  place: PhotoPlace;
  /** White balance: a gain per channel, from a spot the owner said is neutral; null is the photo as taken. */
  balance: [number, number, number] | null;
}

export interface Project {
  projectId: string;
  breed: ProjectBreed | null;
  /** Fit slider values by control id, each −1…1. A control not listed is 0. */
  fit: Record<string, number>;
  /**
   * The swapped ear and tail parts (D-PARTS-1): catalogue kind (`ear`, `tail`) to the part's `id@version`.
   * A kind not listed wears the breed's own.
   */
  parts: Record<string, string>;
  colour: ProjectColour;
  /** The owner's photos of their dog, at most one per view. */
  photos: Partial<Record<ViewName, ProjectPhoto>>;
  /** null is the rest pose. */
  pose: PoseDocument | null;
  /** "Save as my pose": the project's own poses, each a whole pose document with the name it was given. */
  myPoses: { name: string; pose: PoseDocument }[];
  export: ExportSettings;
}

/** A new, empty project: the breed as authored, standing. */
export function makeProject(): Project {
  return {
    projectId: crypto.randomUUID(),
    breed: null,
    fit: {},
    parts: {},
    colour: { baseHex: null, base: null, lightness: 0, lighterBelly: true, pattern: null, paint: null },
    photos: {},
    pose: null,
    myPoses: [],
    export: { printProfile: null, format: 'stl', size: { kind: 'target', dimension: 'height', mm: DEFAULT_TARGET_HEIGHT_MM } },
  };
}

export const useProject = create<Project>(() => makeProject());

const commit = (change: Partial<Project>) => useProject.setState(change);

/** The default parts of the breed the project is on, as `id@version`: not saved, told again by every switchBreed. */
let breedDefaults: { id: string; parts: PartChoices } | null = null;

/**
 * Puts the project on a breed. Fit values, parts and colours carry over (spec §04B "Breed switch"); the new breed's
 * own belly default applies only to a project that has no breed yet. `defaultParts` is the manifest's, as
 * `id@version`: a part the person did not change follows the new breed's default (engine/parts/defaultParts.ts).
 * Trap: the same breed again (the autosave restored, a project opened) changes no part. Its parts are what the
 * person saved, "Breed's own" included.
 */
export function switchBreed(breed: ProjectBreed, lighterBellyDefault: boolean, defaultParts: PartChoices = {}): void {
  const project = useProject.getState();
  const was = !project.breed ? {} : breedDefaults?.id === project.breed.id ? breedDefaults.parts : null;
  const parts = project.breed?.id === breed.id || !was ? project.parts : carryParts(project.parts, was, defaultParts);
  breedDefaults = { id: breed.id, parts: defaultParts };
  commit({ breed, parts, colour: project.breed ? project.colour : { ...project.colour, lighterBelly: lighterBellyDefault } });
}

export function setFit(controlId: string, value: number): void {
  commit({ fit: { ...useProject.getState().fit, [controlId]: value } });
}

/** Swaps the ear or the tail for a catalogue part (`id@version`), or back to the breed's own (null). */
export function setPart(kind: string, ref: string | null): void {
  const { [kind]: _before, ...others } = useProject.getState().parts;
  commit({ parts: ref ? { ...others, [kind]: ref } : others });
}

export function setBaseColour(change: Partial<ProjectColour>): void {
  commit({ colour: { ...useProject.getState().colour, ...change } });
}

/** Puts a pattern on the coat (its stencil copied in, so a later edit of the catalogue never changes this dog), changes its colours or seed, or takes it off (null). The paint stays. */
export function setPattern(pattern: CoatPattern | null): void {
  setBaseColour({ pattern });
}

/** Adds, replaces or (null) removes the photo of one view. */
export function setPhoto(view: ViewName, photo: ProjectPhoto | null): void {
  const { [view]: _, ...others } = useProject.getState().photos;
  commit({ photos: photo ? { ...others, [view]: photo } : others });
}

/** Changes how a photo is laid over the dog: its opacity, place or white balance. Does nothing for a view with no photo. */
export function adjustPhoto(view: ViewName, change: Partial<Omit<ProjectPhoto, 'dataUrl' | 'aspect'>>): void {
  const photo = useProject.getState().photos[view];
  if (photo) setPhoto(view, { ...photo, ...change });
}

/**
 * One finished stroke, undo or redo: the whole paint layer after it, or null for a bare coat (spec §08A
 * `paintStroke`). The steps themselves are kept by src/state/paintStore.ts, not here: they are not saved.
 */
export function setPaint(paint: PaintLayer | null): void {
  setBaseColour({ paint });
}

/**
 * Applies a body preset: its bone turns replace the pose's, and the sliders it sets take its values. Sliders
 * it does not set keep the person's (channel masks, spec §04: a layer overrides only what it owns).
 * The preset's values are COPIED into the project, so a later edit of the catalogue never changes a saved dog.
 */
export function applyPreset(ref: string, preset: PoseDocument): void {
  const pose = useProject.getState().pose;
  commit({ pose: { ...POSE_VERSIONS, layers: [ref], controls: { ...pose?.controls, ...preset.controls }, overrides: { ...preset.overrides } } });
}

export function setControl(controlId: string, value: number): void {
  const pose = useProject.getState().pose;
  commit({ pose: { ...POSE_VERSIONS, ...pose, controls: { ...pose?.controls, [controlId]: value } } });
}

/**
 * One finished hand edit of the pose (a joint turned, a paw dragged, mirror, a reset, Undo, Redo, a saved pose
 * applied): the whole pose after it. The spec's `rotateBone`, `moveTarget`, `mirror` and `resetChannels` in one
 * command, as `setPaint` is for strokes; the edits themselves are made by src/engine/pose/editPose.ts and the
 * Undo steps kept by src/state/poseStore.ts.
 */
export function setPose(pose: PoseDocument | null): void {
  commit({ pose });
}

/** "Save as my pose": the pose as it is now joins the project's own list under `name`. */
export function saveMyPose(name: string): void {
  const { pose, myPoses } = useProject.getState();
  if (pose) commit({ myPoses: [...myPoses, { name, pose }] });
}

export function removeMyPose(index: number): void {
  commit({ myPoses: useProject.getState().myPoses.filter((_, i) => i !== index) });
}

export function setExportSettings(change: Partial<ExportSettings>): void {
  commit({ export: { ...useProject.getState().export, ...change } });
}

/** Open: the opened project replaces the current one whole. */
export function openProject(project: Project): void {
  useProject.setState(project, true);
}

/** New: every choice back to its default, on the same breed. */
export function newProject(): void {
  const { breed, colour } = useProject.getState();
  const parts = breed && breedDefaults?.id === breed.id ? { ...breedDefaults.parts } : {};
  useProject.setState({ ...makeProject(), breed, parts, colour: { ...makeProject().colour, lighterBelly: colour.lighterBelly } }, true); // pattern and paint go too
}
