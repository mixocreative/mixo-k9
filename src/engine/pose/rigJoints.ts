// The joints a person can turn by hand and the limbs they can drag (spec §04 "Manual posing"): how far each
// joint turns from rest, and which three bones a dragged paw or the head moves. Pure data.
// debt: spec §03 puts joint limits and chains in schemas/rig-<version>.json. rig-0.1.0 is a vocabulary stub, so
// the tables live here beside RIG_CONTROLS until the rig is frozen as 1.0.0 (D-RIG-2); move them then, ids unchanged.
// Trap: chain ids are saved in projects (`pose.contacts`). Never rename one; add a new id instead.

export interface RigJoint {
  /**
   * The furthest the joint turns from rest, degrees, whatever the direction: a cone, not a limit per axis.
   * Each is the widest turn any catalogue pose uses, plus room. A preset that turns a joint further is never
   * pulled back: the hand may then go no further out than the preset did (editPose.ts `limitTurn`).
   */
  limitDeg: number;
  /** The child joint the bone points at, where it has several children. Default: its only child. */
  tip?: string;
}

const each = (bones: string[], joint: RigJoint): [string, RigJoint][] => bones.map((bone) => [bone, joint]);
const bothSides = (bone: string, joint: RigJoint) => each([`${bone}.L`, `${bone}.R`], joint);

/** Listed in the order the handles are drawn; a breed without a bone simply has no handle for it. */
export const RIG_JOINTS: Record<string, RigJoint> = Object.fromEntries([
  // The whole dog turns about its hips: no limit, so it can be rolled onto its back.
  // Not spine.01: its joint is the pelvis's own place, so its handle could never be pressed; spine.02 bends the back.
  ['pelvis', { limitDeg: 180, tip: 'spine.02' }],
  ...each(['spine.02', 'spine.03'], { limitDeg: 30 }),
  ['spine.04', { limitDeg: 30, tip: 'neck.01' }],
  ...each(['neck.01', 'neck.02'], { limitDeg: 70 }),
  ['head', { limitDeg: 60, tip: 'snout' }],
  ['jaw', { limitDeg: 35 }],
  ...bothSides('ear.01', { limitDeg: 80 }),
  ...bothSides('ear.02', { limitDeg: 60 }),
  ...bothSides('scapula', { limitDeg: 50 }),
  ...bothSides('upper_arm', { limitDeg: 110 }),
  ...bothSides('forearm', { limitDeg: 140 }),
  ...bothSides('front_pastern', { limitDeg: 120 }),
  ...bothSides('front_paw', { limitDeg: 90 }),
  ...bothSides('thigh', { limitDeg: 110 }),
  ...bothSides('shin', { limitDeg: 130 }),
  ...bothSides('hind_pastern', { limitDeg: 140 }),
  ...bothSides('hind_paw', { limitDeg: 100 }),
  ['tail.01', { limitDeg: 100 }],
  ...each(['tail.02', 'tail.03', 'tail.04', 'tail.05'], { limitDeg: 60 }),
]);

/** Past its limit a joint still gives a little, less and less, and stops this far beyond it (degrees). */
export const LIMIT_SOFT_DEG = 6;

export interface RigChain {
  /**
   * Root, middle and foot. Dragging solves the first two (shoulder and elbow, hip and knee); the foot keeps the
   * way it faces, so a planted paw stays flat and a dragged head keeps looking where it looked.
   */
  bones: readonly [string, string, string];
  /** The joint the person drags and a lock plants: the paw, or the snout. */
  tip: string;
  /** A paw can be locked to the place it stands on. */
  lockable: boolean;
}

const leg = (root: string, middle: string, foot: string, tip: string, side: string): RigChain => ({ bones: [`${root}.${side}`, `${middle}.${side}`, `${foot}.${side}`], tip: `${tip}.${side}`, lockable: true });

export const RIG_CHAINS: Record<string, RigChain> = {
  'front.L': leg('upper_arm', 'forearm', 'front_pastern', 'front_paw', 'L'),
  'front.R': leg('upper_arm', 'forearm', 'front_pastern', 'front_paw', 'R'),
  'hind.L': leg('thigh', 'shin', 'hind_pastern', 'hind_paw', 'L'),
  'hind.R': leg('thigh', 'shin', 'hind_pastern', 'hind_paw', 'R'),
  'head': { bones: ['neck.01', 'neck.02', 'head'], tip: 'snout', lockable: false },
};

/** The bone the whole body hangs from: dragging it moves the dog, and its rest height is the unit of every saved place. */
export const BODY_BONE = 'pelvis';
/** The frame saved places are written in: model axes from the model's origin, in units of the rest height of BODY_BONE. */
export const CONTACT_FRAME = 'rest-pelvis-height-v1';

export type Side = 'L' | 'R';
/** Which side a bone or chain id is on, or null for one on the middle line. */
export const sideOf = (id: string): Side | null => (id.endsWith('.L') ? 'L' : id.endsWith('.R') ? 'R' : null);
/** The same bone or chain on the other side; a middle one is its own mirror. */
export const mirrorId = (id: string): string => (sideOf(id) ? `${id.slice(0, -1)}${id.endsWith('L') ? 'R' : 'L'}` : id);
