// Every named tolerance and limit of the engine, in one place (BUILD-PLAN "Named tolerances").
// Units are in the names: _M metres, _MM millimetres, _MB megabytes.
// Trap: a gate's result never moves its own threshold. Change a value here only in a commit that says why.

// ---- Test tolerances: how far a check may drift before CI fails. Never read by runtime code. ----

/** P0 and goldens: Babylon preview against evaluateGeometry on the same mesh. */
export const VERTEX_PARITY_TOL_M = 1e-6;
/** Goldens: evaluator drift between changes. */
export const GOLDEN_DRIFT_TOL_M = 1e-5;
/** Fitted goldens: a fitted joint against its landmark. */
export const FIT_JOINT_TOL_M = 1e-3;
/** T07: preview mesh against detail mesh at a landmark. */
export const LOD_LANDMARK_TOL_M = 2e-3;
/** T01: paw contact error at print size. */
export const CONTACT_TOL_MM = 0.5;
/** `k9 release`: how far a golden landmark may move in a compatible revision. */
export const REVISION_DRIFT_TOL_M = 1e-3;

const BOUNDS_TOL_FRACTION = 0.001;
const BOUNDS_TOL_FLOOR_MM = 0.02;

/**
 * P0 and §07 step 9: the allowed error on an exported bound.
 * Input: the requested size in mm. Output: max(0.1 % of it, 0.02 mm). No side effects.
 * The floor is why this is a function: 0.1 % of a 10 mm ear is below what any slicer reports.
 */
export function boundsTolMm(sizeMm: number): number {
  return Math.max(sizeMm * BOUNDS_TOL_FRACTION, BOUNDS_TOL_FLOOR_MM);
}

// ---- Runtime and release limits. ----

/** CI fails if `breeds/` in the working tree is larger. A starting guess; Gate A2's measured package replaces it. */
export const BREEDS_BUDGET_MB = 700;

/** Millimetres in a metre: the one unit change of the export, applied once to the export copy (spec §03A). */
export const MM_PER_M = 1000;

/**
 * validateGeometry: a triangle is degenerate when the sine of the angle between two of its edges is at or
 * below this. A ratio, so it reads the same in metres and millimetres. Float32 coordinates carry about 1e-7
 * of noise, so three points meant to be in a line still measure up to that; 1e-6 sits just above it.
 */
export const DEGENERATE_TRIANGLE_SIN_TOL = 1e-6;

// ---- Look numbers (spec §04B "Composition rule"). ----
// debt: the spec keeps these two in look-<ver>.json so they change only with a lookVersion. look-0.1.0 is a
// vocabulary stub with no values; move them there when the look is frozen, and never change them in place after.

/** A full Lightness slider moves the base colour's OKLab L (0…1) by this much, either way. */
export const LIGHTNESS_RANGE_L = 0.18;
/** The lighter belly is the base colour with its OKLab L raised by this much. */
export const BELLY_LIFT_L = 0.12;

// ---- Saved projects (spec §08 "Opened files are untrusted input"). ----

/**
 * A project file larger than this is refused before it is parsed. A dog with no paint is a few kilobytes; paint
 * costs about 15 characters a painted vertex (colour/paintLayer.ts), so a fully painted 200 000-vertex dog is 3 MB.
 */
export const PROJECT_MAX_BYTES = 4_000_000;

/** The default print size, as a target height: DECISIONS O-SIZE's default until Gate B prints record one. */
export const DEFAULT_TARGET_HEIGHT_MM = 80;

// ---- The resolve of posed self-intersection (spec §07, DECISIONS D-SELF-2). ----
// Starting guesses; calibration/resolve-report.md has what they cost on this machine.

/** The most grid nodes the resolve may spend on a desktop. Sets the voxel: about 1/270 of the dog's longest side. */
export const SDF_MAX_VOXELS_DESKTOP = 8_000_000;
/** The same on a phone, where the grid and Manifold's copy of it must fit a tab's memory. Not measured on a phone yet. */
export const SDF_MAX_VOXELS_PHONE = 2_000_000;
/**
 * How far from the surface the grid holds the true distance, in voxels; beyond it the value is clamped.
 * Two: a level set is found between points at most a voxel from the surface (voxeliseSolid.ts has the trade).
 */
export const SDF_BAND_VOXELS = 2;
/**
 * A loose piece of the rebuilt solid under this part of the largest piece's volume is a crumb of a wall or a
 * neck thinner than a voxel, and dropped. A thousandth: below a toe, far below an ear or a tail.
 */
export const RESOLVE_CRUMB_FRACTION = 1e-3;
/**
 * Edges of the rebuilt surface shorter than this part of a voxel are welded away. Only zero-length edges are
 * meant; resolveSelfIntersection.ts says why it must stay tiny.
 */
export const RESOLVE_WELD_VOXELS = 1e-3;
/**
 * On a second or third try the rebuilt field is never read closer to zero than this part of a voxel: a sample
 * nearer the surface is read as this far from it, on its own side. resolveSelfIntersection.ts says why
 * (levelSet's snap). Measured on a howling Pug and a lying Great Dane: 0 leaves 140 to 190 pairs of sheets
 * meeting at a point, 0.15 half of them, 0.3 none to six, and the volume moves by under 0.02 %.
 * Not on the first try: without the snap the surface comes out in twice as many triangles (Pug: 243 000 to
 * 547 000), which is twice the file for the many dogs whose first rebuild already passes.
 * Debt (2026-12-14): the dog that does need a retry, about one rebuilt dog in twenty in test:slow, gets that
 * doubled file and a slower check (a desktop Bernese with swapped parts: 1 240 000 triangles). Next cut: keep
 * the grid and clear only round the points where the first try's sheets touched (RebuiltSolid could hand
 * them back in place of their count), so the retry keeps both the detail and the triangle count.
 */
export const RESOLVE_CLEAR_VOXELS = 0.3;
/**
 * With the field cleared, levelSet looks for the surface along each grid edge to within this part of a voxel
 * instead of drawing a straight line between the two samples, which the clearing has moved. Without it a face
 * lying on the grid's nodes comes out a quarter of a voxel proud (the folded-tube test: volume 1.3 % over).
 */
export const RESOLVE_CLEAR_SEEK_VOXELS = 0.02;
/** How far, in voxels, two sheets of the rebuilt surface that meet at a point are pulled apart. */
export const RESOLVE_NUDGE_VOXELS = 0.05;
/**
 * How many times a folded dog is rebuilt before its export is Failed, and the share of the grid budget each
 * further try gets. A rebuild can fail its own solid check by where the grid happens to fall (measured: a
 * sitting Labrador with swapped ears, 4 crossing pairs at 8 000 000 nodes, none at 6 400 000). The further
 * tries also clear the field (RESOLVE_CLEAR_VOXELS), so they do not rest on luck alone.
 */
export const RESOLVE_ATTEMPTS = 3;
export const RESOLVE_RETRY_BUDGET = 0.8;

// ---- Ear and tail parts (D-PARTS-1, D-PARTS-2) ----

/**
 * The share of a vertex's skin weight an ear's or the tail's bones must hold for it to count as the breed's own
 * ear or tail, the skin a swapped part replaces. Half: the vertex follows that chain more than everything else.
 */
export const OWN_SKIN_WEIGHT = 0.5;

/**
 * On a socket base (D-PARTS-3) the socket patch is tagged 1 on the cage; the export's subdivision carries the tag
 * onto the faces round the patch falling off linearly (0.75, 0.5, 0.25 one level-2 row out). Only the patch and
 * its ring keep a full 1, so anything lower is not the socket. Trap: 0.5 would take the first row outside too.
 */
export const SOCKET_TAG = 0.99;

// ---- Coat paint (DECISIONS D-COLOUR-1). ----

/**
 * Paint moved to another model of the breed (D-REOPEN-2, colour/paintLayer.ts): a new vertex takes the paint of
 * the nearest old painted point if one lies within this. About two edges of a 50 000-vertex Labrador: enough to
 * bridge a re-meshed surface, too short to jump from one leg to the other.
 */
export const PAINT_TRANSFER_REACH_M = 0.012;
/** The brush's radius on the dog itself, centimetres: the least is under one edge of the detail mesh (so one vertex), the most covers a flank. */
export const BRUSH_MIN_CM = 0.2;
export const BRUSH_MAX_CM = 8;
/**
 * The owner's photos (spec §04B): the longest side a photo is scaled down to before it goes in the project, its
 * JPEG quality, and the most characters one may take there. 1024 px shows a dog's markings at the size a
 * vertex can hold them; four such photos are about a megabyte of project.
 * Trap: 4 × PHOTO_MAX_CHARS plus the paint must stay under PROJECT_MAX_BYTES, or a project the app saved
 * itself would be refused on open.
 */
export const PHOTO_MAX_SIDE_PX = 1024;
export const PHOTO_JPEG_QUALITY = 0.85;
export const PHOTO_MAX_CHARS = 600_000;
/** How many strokes Undo keeps. */
export const PAINT_UNDO_STEPS = 40;

// ---- standing alone (checkStands.ts) ----

/** A vertex this share of the dog's height above its lowest point still counts as touching the floor: paws are never level to the micron. */
export const STAND_CONTACT_SHARE = 0.02;
/** The centre of mass must be this share of the dog's longest floor side inside the outline of what touches the floor. */
export const STAND_MARGIN_SHARE = 0.01;

// ---- Posing by hand (DECISIONS D-POSE-1). ----

/** Undo steps of the pose kept for the session: whole pose documents, a few kilobytes each. */
export const POSE_UNDO_STEPS = 60;
