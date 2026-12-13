# src/stages/pose/ - the Pose step and its two posing modes

What the person does here: puts the dog in a position. Pose (`pose`) is the quick start, a catalogue pose and
four sliders; Rotate joints (`pose.rotate`) and Drag paws (`pose.drag`) are where the dog is posed by hand,
on top of whichever pose was picked (DECISIONS D-POSE-1). Nothing here is lost by moving on: the pose, the
hand edits, the locked paws and "My poses" are in the project, so they are autosaved and in the saved file.

| File | Job |
| --- | --- |
| PosePanel.tsx | Pose: the catalogue's poses as a thumbnail tile grid, the "needs a base" or "tips over" note, Save as my pose and the project's own poses, Undo and Redo, the four rig sliders |
| PoseToolsPanel.tsx | the two modes' controls. Rotate joints: the selected joint's name, Twist, Reset this joint. Drag paws: a Lock key per paw. Both: Undo, Redo, Back to the pose, Copy left side to right and right to left, the four views, the notes (joint at its stop, place out of reach, tips over) |

Ways in and out. Pose is a step: any step key leads in and out. The two modes are entered by the step's own keys
(`pose.go.pose.rotate`, `pose.go.pose.drag`), left by Done (`pose.rotate.primary`, `pose.drag.primary`), and
each has a key to the other (`pose.rotate.go.pose.drag`, `pose.drag.go.pose.rotate`): they are two tools on one
pose, so switching keeps everything. Entering a mode shows the handles over the dog and gives presses on a
handle to the tool; leaving hides them and gives the pointer back to the orbit. A press beside every handle
turns the view in either mode.

Who does the work. The panels only call commands: `src/state/projectStore.ts` (`applyPreset`, `setControl`,
`setPose`, `saveMyPose`, `removeMyPose`: saved) and `src/state/poseStore.ts` (selection, Undo steps, and the
tool commands `twistSelected`, `resetSelected`, `resetAllEdits`, `mirrorSide`, `toggleLock`: not saved). The
drags are made in `src/render/syncPose.ts`, which owns the pointer while a mode is on, and drawn by
`src/render/PoseOverlay.tsx`. Every number of a hand edit comes from `src/engine/pose/editPose.ts`.

Traps:
- Picking a catalogue pose replaces the whole pose, hand edits and locks included (it is one Undo step, so
  Undo brings them back). A slider does not: it turns its bones under the hand edits.
- A preset tile is shown as chosen only while the pose is that preset untouched; once edited, the "Posed by
  hand" line says so instead.
- No panel names a pose: the list is the catalogue's. Joint names are looked up by bone id (`joint.<base>`)
  with `tOr`, so a bone added to the rig shows its id until it has a word.
- The "tips over" note is the engine's check and speaks only for a dog whose PRESET stood (see
  `src/engine/checkStands.ts`); an unedited preset uses the catalogue's own `groundContact.freeStanding`.
- Undo here covers every pose change of the session (presets, sliders, hand edits, mirror, resets, a saved
  pose applied), not fit or colour. Paint has its own (`paintStore`).
