import { beforeEach, expect, test } from 'vitest';
import { quatFromAxisDeg } from '../engine/math3d';
import type { PoseDocument } from '../engine/pose/composePose';
import { commitPose, previewPose, redoPose, undoPose, usePoseTool } from './poseStore';
import { applyPreset, newProject, setControl, setPose, useProject } from './projectStore';

const preset: PoseDocument = { schemaVersion: '0.1.0', rigVersion: '0.1.0', overrides: { head: { fkDelta: quatFromAxisDeg([1, 0, 0], 10) } } };
const edited = (deg: number): PoseDocument => ({ ...useProject.getState().pose!, edits: { head: { fkDelta: quatFromAxisDeg([0, 1, 0], deg), owner: 'fk' } } });

beforeEach(() => newProject());

test('every pose change is one Undo step: a preset, a hand edit, a drag; Redo puts each back', () => {
  applyPreset('a-pose@1', preset);
  const posed = useProject.getState().pose;
  setPose(edited(20));
  const turned = useProject.getState().pose;
  // A drag shows many poses and is one step: the pose from before it.
  previewPose(edited(25));
  previewPose(edited(30));
  commitPose(edited(35), turned);
  expect(usePoseTool.getState().undo).toHaveLength(3);

  undoPose();
  expect(useProject.getState().pose).toBe(turned);
  undoPose();
  expect(useProject.getState().pose).toBe(posed);
  undoPose();
  expect(useProject.getState().pose).toBeNull();
  redoPose();
  redoPose();
  expect(useProject.getState().pose).toBe(turned);
  // A new edit after Undo drops what could have been redone.
  setPose(edited(5));
  expect(usePoseTool.getState().redo).toEqual([]);
});

test('one slider dragged is one step, and another project arriving drops the steps', () => {
  applyPreset('a-pose@1', preset);
  for (const value of [0.1, 0.2, 0.3]) setControl('headTurn', value);
  setControl('tailLift', 0.5);
  expect(usePoseTool.getState().undo).toHaveLength(3); // the preset, head turn, tail
  undoPose();
  expect(useProject.getState().pose?.controls).toEqual({ headTurn: 0.3 });
  undoPose();
  expect(useProject.getState().pose?.controls).toEqual({});
  newProject();
  expect(usePoseTool.getState().undo).toEqual([]);
});
