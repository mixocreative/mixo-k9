// The semantic pose sliders of spec §04 (R02): head turn, tail, ears, jaw. Each turns a few bones about one
// model axis; a value of 1 is the full turn below, shared out along the chain.
// Axes are the model's at rest: +X across, +Y up, +Z forward (spec §03). A turn is right-handed about its axis.
// debt: spec §03 puts control ids and ranges in schemas/rig-<version>.json. rig-0.1.0 is a vocabulary stub, so
// the table lives here until the rig is frozen as 1.0.0 (D-RIG-2); move it then, ids unchanged.
// Trap: these ids are saved in projects and presets (`pose.controls`). Never rename one; add a new id instead.

export interface RigControl {
  /** The slider's ends; 0 is always "as the preset left it". */
  min: number;
  max: number;
  /** At value 1: each bone turns `deg` about `axis`. */
  turns: { bone: string; axis: readonly [number, number, number]; deg: number }[];
}

const X = [1, 0, 0] as const;
const Y = [0, 1, 0] as const;
const Z = [0, 0, 1] as const;
const along = (bones: string[], axis: readonly [number, number, number], totalDeg: number) =>
  bones.map((bone) => ({ bone, axis, deg: totalDeg / bones.length }));

export const RIG_CONTROLS: Record<string, RigControl> = {
  // Positive looks to the dog's left (+X). 45° in all: past it the skin of the neck crease passes through itself
  // on every draft sculpt so far, and near 45° it still can on some (measured 3 to 14 triangle pairs), so a
  // full head turn may export Failed until the resolve step exists (DECISIONS O-SELF).
  headTurn: { min: -1, max: 1, turns: along(['neck.01', 'neck.02', 'head'], Y, 45) },
  // Positive raises the tail (it points back, so a turn about +X lifts its tip).
  tailLift: { min: -1, max: 1, turns: along(['tail.01', 'tail.02', 'tail.03', 'tail.04', 'tail.05'], X, 90) },
  // Swings each ear out and up, away from the head: opposite turns about the forward axis. It only lifts: a
  // negative value would press the ear through the skull.
  earLift: { min: 0, max: 1, turns: [{ bone: 'ear.01.L', axis: Z, deg: 50 }, { bone: 'ear.01.R', axis: Z, deg: -50 }] },
  // The jaw points forward, so a turn about +X drops it. It only opens.
  jawOpen: { min: 0, max: 1, turns: [{ bone: 'jaw', axis: X, deg: 25 }] },
};
