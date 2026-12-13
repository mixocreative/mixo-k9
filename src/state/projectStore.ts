// Holds the project: everything a person chose about their dog (spec §11 "State ownership"). Saved in the
// project file and the autosave; reset by New or Open.
// The UI changes it only through the commands below (spec §08A), never with setState.
// debt: no undo history yet (R14). Each command is already the unit an undo step will be; add `history` around
// `commit` when it ships.
import { create } from 'zustand';
import type { ExportSettings } from '../contracts/exportSnapshot';
import type { CoatColour } from '../engine/colour/mixCoatColour';
import { DEFAULT_TARGET_HEIGHT_MM } from '../engine/limits';
import type { PoseDocument } from '../engine/pose/composePose';

/** The breed a project is on, with the revisions it was last saved against (spec §08 "Saved project"). */
export interface ProjectBreed { id: string; assetRevision: string; topologyRevision: string; rigVersion: string; lookVersion: string }

export interface ProjectColour extends CoatColour {
  /** The catalogue swatch `baseHex` came from, as `id@version`, or null. The hex is what counts (spec §01 rule 5). */
  base: string | null;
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
  /** null is the rest pose. */
  pose: PoseDocument | null;
  export: ExportSettings;
}

/** A new, empty project: the breed as authored, standing. */
export function makeProject(): Project {
  return {
    projectId: crypto.randomUUID(),
    breed: null,
    fit: {},
    parts: {},
    colour: { baseHex: null, base: null, lightness: 0, lighterBelly: true },
    pose: null,
    export: { printProfile: null, format: 'stl', size: { kind: 'target', dimension: 'height', mm: DEFAULT_TARGET_HEIGHT_MM } },
  };
}

export const useProject = create<Project>(() => makeProject());

const commit = (change: Partial<Project>) => useProject.setState(change);
const POSE_VERSIONS = { schemaVersion: '0.1.0', rigVersion: '0.1.0' };

/**
 * Puts the project on a breed. Fit values, parts and colours carry over (spec §04B "Breed switch"); the new breed's
 * own belly default applies only to a project that has no breed yet.
 */
export function switchBreed(breed: ProjectBreed, lighterBellyDefault: boolean): void {
  const project = useProject.getState();
  commit({ breed, colour: project.breed ? project.colour : { ...project.colour, lighterBelly: lighterBellyDefault } });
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
  useProject.setState({ ...makeProject(), breed, colour: { ...makeProject().colour, lighterBelly: colour.lighterBelly } }, true);
}
