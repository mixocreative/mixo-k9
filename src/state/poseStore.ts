// Holds the posing tools' own state (DECISIONS D-POSE-1): which joint or paw is selected, the handles on show,
// what the last drag ran into, and the Undo and Redo steps of the pose. Never saved: the POSE is in the project
// (projectStore `pose`), this is only how the person is holding the dog.
// Undo keeps whole pose documents: one is a few kilobytes, and every command replaces the pose and never
// changes the old one, so a step back is the pose that was there before.
import { create } from 'zustand';
import type { SkeletonData } from '../contracts/meshData';
import { resolveMorphWeights } from '../engine/fit/applyFit';
import { fitJoints } from '../engine/fit/fitJoints';
import { POSE_UNDO_STEPS } from '../engine/limits';
import type { Vec3 } from '../engine/math3d';
import type { PoseDocument } from '../engine/pose/composePose';
import { isLocked, lockPaw, mirrorPose, resetEdits, resetJoint, setTwistDeg } from '../engine/pose/editPose';
import type { Side } from '../engine/pose/rigJoints';
import { useBreeds } from './breedStore';
import { setPose, useProject } from './projectStore';

/** One handle drawn over the dog. Places are in the scene's space (metres, the floor lift included). */
export interface PoseMark {
  /** A bone id (Rotate joints), a chain id or the body bone (Drag paws). */
  id: string;
  kind: 'joint' | 'target' | 'body';
  at: Vec3;
  side: Side | null;
}

export interface PoseToolState {
  /** The id of the selected mark, or null. Cleared when the mode changes. */
  selected: string | null;
  marks: PoseMark[];
  /** The skeleton as thin lines, joint to joint, by the side each is on. */
  bones: { from: Vec3; to: Vec3; side: Side | null }[];
  /** The joint that is at its limit: its handle shows the stop until the next press. */
  stop: string | null;
  /** Places asked for that could not be reached (a paw dragged too far, a locked paw the body left behind): the tip and where it should be. */
  missed: { from: Vec3; to: Vec3 }[];
  /** False: the hand edits tipped a dog that stood on its preset (engine/pose/checkPoseStands.ts). null: cannot tell. */
  stands: boolean | null;
  undo: (PoseDocument | null)[];
  redo: (PoseDocument | null)[];
}

export const usePoseTool = create<PoseToolState>(() => ({ selected: null, marks: [], bones: [], stop: null, missed: [], stands: null, undo: [], redo: [] }));

// True while this store itself is putting a pose in the project (a drag in progress, Undo, Redo): not a new step.
let quiet = false;
// The slider the last step was made by: a drag of one slider is one step, not one a tick.
let lastSlider: string | null = null;

/** The one slider that changed between two poses and nothing else, or null. */
function sliderBetween(before: PoseDocument | null, now: PoseDocument | null): string | null {
  if (!before || !now || before.overrides !== now.overrides || before.edits !== now.edits || before.contacts !== now.contacts || before.bodyMoveNorm !== now.bodyMoveNorm) return null;
  const ids = new Set([...Object.keys(before.controls ?? {}), ...Object.keys(now.controls ?? {})]);
  const changed = [...ids].filter((id) => (before.controls?.[id] ?? 0) !== (now.controls?.[id] ?? 0));
  return changed.length === 1 ? changed[0] : null;
}

// Every change of the project's pose is a step, whoever made it (a preset, a slider, a tool, a saved pose):
// the pose before it becomes an Undo step. Another project arriving (Open, New) is not: the steps are dropped,
// or Undo would bring back another dog's pose.
useProject.subscribe((project, before) => {
  if (project.projectId !== before.projectId) {
    lastSlider = null;
    usePoseTool.setState({ undo: [], redo: [], selected: null, stop: null });
    return;
  }
  if (project.pose === before.pose || quiet) return;
  const slider = sliderBetween(before.pose, project.pose);
  if (slider && slider === lastSlider) return;
  lastSlider = slider;
  usePoseTool.setState({ undo: [...usePoseTool.getState().undo, before.pose].slice(-POSE_UNDO_STEPS), redo: [] });
});

function put(pose: PoseDocument | null): void {
  quiet = true;
  try { setPose(pose); } finally { quiet = false; }
}

/** A drag in progress: shows the pose without making a step. End it with commitPose, or with previewPose(the pose before). */
export const previewPose = put;

/** A finished drag: `next` is the pose, and `before` (the pose when the drag began) becomes one Undo step. */
export function commitPose(next: PoseDocument | null, before: PoseDocument | null): void {
  lastSlider = null;
  put(next);
  usePoseTool.setState({ undo: [...usePoseTool.getState().undo, before].slice(-POSE_UNDO_STEPS), redo: [] });
}

export function undoPose(): void {
  const { undo, redo } = usePoseTool.getState();
  if (!undo.length) return;
  lastSlider = null;
  usePoseTool.setState({ undo: undo.slice(0, -1), redo: [...redo, useProject.getState().pose], stop: null });
  put(undo[undo.length - 1]);
}

export function redoPose(): void {
  const { undo, redo } = usePoseTool.getState();
  if (!redo.length) return;
  lastSlider = null;
  usePoseTool.setState({ undo: [...undo, useProject.getState().pose], redo: redo.slice(0, -1), stop: null });
  put(redo[redo.length - 1]);
}

/**
 * The skeleton the tools pose: the loaded breed's, its joints moved with the project's fit (fitJoints), as the
 * dog on show is solved. Preview and detail mesh carry the same bones at the same places
 * (tests/unit/breed-evaluation.test.ts), so either answers for both.
 * Trap: not `previewMesh.skeleton` as it is. That is the default dog's; on a fitted dog a locked paw would be
 * held where the default dog's paw is.
 */
export const poseSkeleton = (): SkeletonData | null => {
  const mesh = useBreeds.getState().loaded?.previewMesh;
  return mesh ? fitJoints(mesh, resolveMorphWeights(mesh.morphs.map((morph) => morph.name), useProject.getState().fit)) : null;
};

export function selectMark(id: string | null): void {
  usePoseTool.setState({ selected: id, stop: null });
}

/** The commands of the tool panels. Each is one step (the project's pose changes once, and the subscription above records it). */
export function twistSelected(twistDeg: number): void {
  const [skeleton, bone] = [poseSkeleton(), usePoseTool.getState().selected];
  if (!skeleton || !bone) return;
  const { pose, atStop } = setTwistDeg(skeleton, useProject.getState().pose, bone, twistDeg);
  // A slider drag is many calls: all but the first join the step the first one made.
  const first = lastSlider !== `twist:${bone}`;
  if (first) setPose(pose); else put(pose);
  lastSlider = `twist:${bone}`;
  usePoseTool.setState({ stop: atStop ? bone : null });
}

export function resetSelected(): void {
  const [skeleton, bone] = [poseSkeleton(), usePoseTool.getState().selected];
  if (skeleton && bone) setPose(resetJoint(skeleton, useProject.getState().pose, bone));
  usePoseTool.setState({ stop: null });
}

/** Reset all to the preset: every hand edit goes, the preset and the sliders stay. */
export function resetAllEdits(): void {
  setPose(resetEdits(useProject.getState().pose));
  usePoseTool.setState({ stop: null });
}

export function mirrorSide(from: Side): void {
  setPose(mirrorPose(useProject.getState().pose, from));
}

export function toggleLock(chainId: string): void {
  const skeleton = poseSkeleton();
  const pose = useProject.getState().pose;
  if (skeleton) setPose(lockPaw(skeleton, pose, chainId, !isLocked(pose, chainId)));
}
