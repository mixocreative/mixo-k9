// Is the posing tools while a Pose mode is on (DECISIONS D-POSE-1): keeps the handles over the dog where its
// joints are, and turns a press on a handle into a joint turn (Rotate joints) or a pull on a paw, the head or
// the body (Drag paws). The handles are drawn by PoseOverlay.tsx from the state set here; every number of the
// pose comes from src/engine/pose/editPose.ts.
// No Babylon import here: it talks to the scene only through the Viewport.
//
// Trap: the engine poses in model space and puts the dog on the floor afterwards (resolveDogState `liftM`).
// A handle on screen is in the scene's space, so it is the engine's place PLUS the lift, and a place dragged
// to on screen goes to the engine MINUS the lift. The lift of the moment the drag began is used all through
// it: the dog may rise or sink under the pointer while a paw is pulled, and the paw must not chase it.
import type { MeshData } from '../contracts/meshData';
import { projectPoint } from '../engine/colour/photoProjection';
import { quatFromAxisDeg, type Vec3 } from '../engine/math3d';
import type { PoseDocument } from '../engine/pose/composePose';
import { checkPoseStands } from '../engine/pose/checkPoseStands';
import { boneAxis, dragTarget, findUnreached, measurePose, moveBody, rotateJoint } from '../engine/pose/editPose';
import { BODY_BONE, RIG_CHAINS, RIG_JOINTS, sideOf } from '../engine/pose/rigJoints';
import type { DogState } from '../engine/resolveDogState';
import { commitPose, previewPose, selectMark, usePoseTool, type PoseMark } from '../state/poseStore';
import { useProject } from '../state/projectStore';
import { useSession } from '../state/sessionStore';
import type { PointerTool } from './pointerTool';
import type { Viewport } from './renderScene';

/** How near a press must be to a handle to take it, CSS pixels: a finger gets a 52 px target, a mouse a 32 px one. */
const REACH_COARSE_PX = 26;
const REACH_FINE_PX = 16;
/** A zoom closes on a handle this near the pointer; further off, it zooms about the dog's middle. */
const ZOOM_REACH_PX = 120;
/**
 * Rotate joints turns a bone as if its far end were held this far from the joint on screen, whatever the
 * bone's real length: a 2 cm ear bone and a 20 cm thigh then turn at the same speed under the finger.
 */
const LEVER_PX = 70;

const sub = (a: Vec3, b: Vec3): Vec3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const add = (a: Vec3, b: Vec3, scale = 1): Vec3 => [a[0] + b[0] * scale, a[1] + b[1] * scale, a[2] + b[2] * scale];
const dot = (a: Vec3, b: Vec3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a: Vec3, b: Vec3): Vec3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = (a: Vec3): Vec3 => { const length = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / length, a[1] / length, a[2] / length]; };
/** Where a ray meets the plane through `point` square to `normal`. */
const meetPlane = (origin: Vec3, direction: Vec3, point: Vec3, normal: Vec3): Vec3 => add(origin, direction, dot(sub(point, origin), normal) / (dot(direction, normal) || 1e-9));

export interface PoseSync {
  /** Call after every drive of the dog: the mesh on show, its morph weights and what the engine resolved. */
  setPosed(mesh: MeshData, state: DogState): void;
  stop(): void;
}

type Drag =
  | { kind: 'rotate'; bone: string; before: PoseDocument | null; joint: Vec3; normal: Vec3; grab: Vec3; lever: Vec3 }
  | { kind: 'target'; chainId: string; before: PoseDocument | null; plane: Vec3; normal: Vec3; grab: Vec3; liftM: number }
  | { kind: 'body'; before: PoseDocument | null; plane: Vec3; normal: Vec3; grab: Vec3 };

/** Input: the running viewport. Output: the sync. Side effects: store subscriptions; owns the pointer while a Pose mode is on. */
export function startPoseSync(viewport: Viewport): PoseSync {
  let shown: { mesh: MeshData; state: DogState } | null = null;
  let drag: Drag | null = null;
  let moved = false;

  const mode = () => {
    const { stage, dialog } = useSession.getState();
    return dialog === null && (stage === 'pose.rotate' || stage === 'pose.drag') ? stage : null;
  };

  /** Works out the handles for the mode that is on, from the joints the engine just solved. */
  const mark = () => {
    const on = mode();
    if (!on || !shown) return usePoseTool.setState({ marks: [], bones: [], missed: [] });
    // The FITTED skeleton, here and in the tool below: the handles are drawn on the joints the dog on show bends
    // at, and a drag is measured on the same ones. The mesh's own skeleton is the default dog's.
    const { skeleton, worldMatrices, liftM } = shown.state;
    const place = (bone: string): Vec3 | null => {
      const joint = skeleton.names.indexOf(bone);
      return joint < 0 ? null : [worldMatrices[joint * 16 + 12], worldMatrices[joint * 16 + 13] + liftM, worldMatrices[joint * 16 + 14]];
    };
    const marks: PoseMark[] = [];
    const bones: { from: Vec3; to: Vec3; side: PoseMark['side'] }[] = [];
    // The bones a handle exists for, plus each limb's tip, so a leg is drawn down to its paw and a head to its snout.
    const drawn = new Set([...Object.keys(RIG_JOINTS), ...Object.values(RIG_CHAINS).map((chain) => chain.tip)]);
    for (const bone of drawn) {
      // Drawn to its nearest ancestor that has a handle, so a skipped bone (spine.01) leaves no gap; and not
      // to the rig's root on the floor, which is no part of the dog.
      let parent = skeleton.parents[skeleton.names.indexOf(bone)] ?? -1;
      while (parent >= 0 && !drawn.has(skeleton.names[parent])) parent = skeleton.parents[parent];
      const [to, from] = [place(bone), parent >= 0 ? place(skeleton.names[parent]) : null];
      if (to && from) bones.push({ from, to, side: sideOf(bone) });
    }
    if (on === 'pose.rotate') {
      for (const bone of Object.keys(RIG_JOINTS)) {
        const at = place(bone);
        if (at) marks.push({ id: bone, kind: 'joint', at, side: sideOf(bone) });
      }
    } else {
      const body = place(BODY_BONE);
      if (body) marks.push({ id: BODY_BONE, kind: 'body', at: body, side: null });
      for (const [chainId, chain] of Object.entries(RIG_CHAINS)) {
        const at = place(chain.tip);
        if (at && chain.bones.every((bone) => skeleton.names.includes(bone))) marks.push({ id: chainId, kind: 'target', at, side: sideOf(chainId) });
      }
    }
    const pose = useProject.getState().pose;
    const missed = findUnreached(skeleton, pose).flatMap(({ chainId, target }) => {
      const from = place(RIG_CHAINS[chainId].tip);
      return from ? [{ from, to: add(target, [0, liftM, 0]) }] : [];
    });
    usePoseTool.setState({ marks, bones, missed: [...missed, ...dragMissed] });
  };
  // The place a drag in progress asked for and did not get.
  let dragMissed: { from: Vec3; to: Vec3 }[] = [];

  /** The handle under a ray, by distance on screen: handles are drawn over the dog, so depth does not hide one. */
  const pick = (origin: Vec3, direction: Vec3, reach = matchMedia('(pointer: coarse)').matches ? REACH_COARSE_PX : REACH_FINE_PX): PoseMark | null => {
    const { camera } = viewport.getView();
    const [x, y] = projectPoint(camera, origin[0] + direction[0], origin[1] + direction[1], origin[2] + direction[2]);
    let [best, bestPx]: [PoseMark | null, number] = [null, reach];
    for (const candidate of usePoseTool.getState().marks) {
      const [px, py, depth] = projectPoint(camera, candidate.at[0], candidate.at[1], candidate.at[2]);
      const away = Math.hypot(px - x, py - y);
      if (depth > 0 && away <= bestPx) [best, bestPx] = [candidate, away];
    }
    return best;
  };

  /** How many metres one CSS pixel is, at a place in the scene, across the view. */
  const metresPerPixel = (at: Vec3, across: Vec3): number => {
    const { camera } = viewport.getView();
    const [a, b] = [projectPoint(camera, at[0], at[1], at[2]), projectPoint(camera, at[0] + across[0] * 0.01, at[1] + across[1] * 0.01, at[2] + across[2] * 0.01)];
    return 0.01 / (Math.hypot(b[0] - a[0], b[1] - a[1]) || 1);
  };

  const tool: PointerTool = {
    begin(origin, direction) {
      const hit = pick(origin, direction);
      if (!hit || !shown) return false; // beside every handle: the press turns the view
      selectMark(hit.id);
      const before = useProject.getState().pose;
      const normal = unit(sub(hit.at, origin));
      const grab = meetPlane(origin, direction, hit.at, normal);
      moved = false;
      if (hit.kind === 'joint') {
        const { skeleton } = shown.state;
        // The bone as it lies in the view's plane. One pointing at the camera has no direction there: use "down the screen".
        const axis = boneAxis(skeleton, measurePose(skeleton, before), hit.id);
        let flat = add(axis, normal, -dot(axis, normal));
        if (Math.hypot(...flat) < 0.25) flat = add([0, -1, 0], normal, dot([0, 1, 0], normal));
        if (Math.hypot(...flat) < 0.25) flat = cross(normal, [1, 0, 0]);
        const across = unit(flat);
        drag = { kind: 'rotate', bone: hit.id, before, joint: hit.at, normal, grab, lever: [across[0], across[1], across[2]].map((value) => value * LEVER_PX * metresPerPixel(hit.at, across)) as Vec3 };
      } else if (hit.kind === 'target') {
        drag = { kind: 'target', chainId: hit.id, before, plane: hit.at, normal, grab: sub(hit.at, grab), liftM: shown.state.liftM };
      } else {
        drag = { kind: 'body', before, plane: hit.at, normal, grab };
      }
      return true;
    },
    move(origin, direction) {
      if (!drag || !shown) return;
      const { skeleton } = shown.state;
      moved = true;
      if (drag.kind === 'rotate') {
        // The bone's far end goes where the pointer carried it, round the joint, in the plane across the view.
        const held = add(drag.lever, sub(meetPlane(origin, direction, drag.joint, drag.normal), drag.grab));
        const angle = Math.atan2(dot(drag.normal, cross(drag.lever, held)), dot(drag.lever, held));
        const { pose, atStop } = rotateJoint(skeleton, drag.before, drag.bone, quatFromAxisDeg(drag.normal, (angle * 180) / Math.PI));
        usePoseTool.setState({ stop: atStop ? drag.bone : null });
        previewPose(pose);
      } else if (drag.kind === 'target') {
        const asked = add(meetPlane(origin, direction, drag.plane, drag.normal), drag.grab);
        const { pose, reached } = dragTarget(skeleton, drag.before, drag.chainId, add(asked, [0, -drag.liftM, 0]));
        // Set before the pose: the pose change redraws the handles, and they read this.
        const chain = RIG_CHAINS[drag.chainId];
        const tip = measurePose(skeleton, pose);
        const joint = tip.index.get(chain.tip)!;
        dragMissed = reached ? [] : [{ from: [tip.positions[joint * 3], tip.positions[joint * 3 + 1] + drag.liftM, tip.positions[joint * 3 + 2]], to: asked }];
        previewPose(pose);
      } else {
        previewPose(moveBody(skeleton, drag.before, sub(meetPlane(origin, direction, drag.plane, drag.normal), drag.grab)));
      }
    },
    end() {
      if (!drag) return;
      const { before } = drag;
      drag = null;
      dragMissed = [];
      // One drag is one command (spec §08A): the project already shows the pose; Undo gets the one before it.
      if (moved) commitPose(useProject.getState().pose, before);
      mark();
      checkStanding();
    },
    cancel() {
      if (!drag) return;
      const { before } = drag;
      drag = null;
      dragMissed = [];
      if (moved) previewPose(before); // a second finger landed: the press was the start of a two-finger turn
    },
    // A zoom closes on the handle nearest the pointer or between the fingers: on a phone that is how crowded
    // joints (a paw, the ears) are pulled apart before one is pressed.
    probe: (origin, direction) => pick(origin, direction, ZOOM_REACH_PX)?.at ?? null,
  };

  /** After an edit ends, not during a drag: two evaluations of the mesh (checkPoseStands.ts). */
  const checkStanding = () => {
    if (!shown || drag) return;
    usePoseTool.setState({ stands: checkPoseStands(shown.mesh, shown.state.morphWeights, useProject.getState().pose) });
  };

  // The tools have the pointer only in a Pose mode with no dialog over it.
  let toolOn = false;
  const giveTool = () => {
    const on = mode() !== null;
    if (on !== toolOn) {
      toolOn = on;
      viewport.setPointerTool(on ? tool : null);
    }
  };
  let lastMode = mode();
  const stops = [
    useSession.subscribe(() => {
      const now = mode();
      if (now !== lastMode) {
        lastMode = now;
        selectMark(null); // a joint is not a paw: the selection does not carry from one mode to the other
        mark();
      }
      giveTool();
    }),
  ];

  return {
    setPosed(mesh, state) {
      shown = { mesh, state };
      mark();
      checkStanding();
    },
    stop() {
      for (const stop of stops) stop();
      if (toolOn) viewport.setPointerTool(null);
    },
  };
}
