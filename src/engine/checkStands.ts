// Says whether a posed dog stands by itself: its centre of mass must be over what it touches the floor with.
// For a dog posed by hand, where no catalogue note can say it (a preset carries `groundContact.freeStanding`).
// Pure; the units are whatever the positions are in.
// Trap: it reads the pose literally. A catalogue Sit holds its front paws a few centimetres off the floor and
// would rock onto them; this calls that "does not stand" (measured 2026-12-14: 13 of 20 presets, all the sitting
// and lying ones). So never show its answer alone: pose/checkPoseStands.ts asks it only whether a HAND EDIT
// tipped a dog that stood before the edit.
import { STAND_CONTACT_SHARE, STAND_MARGIN_SHARE } from './limits';

type Point = [number, number];

/** The convex hull of points on the floor, counter-clockwise (Andrew's monotone chain). */
function hullOf(points: Point[]): Point[] {
  const sorted = [...points].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const cross = (o: Point, a: Point, b: Point) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
  const half = (list: Point[]) => {
    const chain: Point[] = [];
    for (const point of list) {
      while (chain.length >= 2 && cross(chain[chain.length - 2], chain[chain.length - 1], point) <= 0) chain.pop();
      chain.push(point);
    }
    return chain.slice(0, -1);
  };
  return sorted.length < 3 ? sorted : [...half(sorted), ...half(sorted.reverse())];
}

/**
 * Input: x, y, z per vertex (Y up), three vertex numbers per triangle of a closed surface, and how thick the
 * floor band is as a share of the dog's height (STAND_CONTACT_SHARE unless the caller wants a firmer stand).
 * Output: true if the dog stays up on a flat floor without a base or a support.
 * How: the floor contact is every vertex within STAND_CONTACT_SHARE of the dog's height above its lowest point;
 * the centre of mass is the surface's volume centroid (a solid print; a hollow one differs little). It stands
 * when that centre, seen from above, is inside the contact's outline by STAND_MARGIN_SHARE of the dog's length.
 * Trap: a surface that folds through itself counts the overlap twice. That shifts the centre a little toward
 * the fold, which is where the real mass is too; it is a warning, never the label.
 */
export function checkStands(positions: Float32Array, indices: Uint32Array, contactShare = STAND_CONTACT_SHARE): boolean {
  let [low, high, minX, maxX, minZ, maxZ] = [Infinity, -Infinity, Infinity, -Infinity, Infinity, -Infinity];
  for (let i = 0; i < positions.length; i += 3) {
    low = Math.min(low, positions[i + 1]); high = Math.max(high, positions[i + 1]);
    minX = Math.min(minX, positions[i]); maxX = Math.max(maxX, positions[i]);
    minZ = Math.min(minZ, positions[i + 2]); maxZ = Math.max(maxZ, positions[i + 2]);
  }
  if (!(high > low)) return true; // nothing to tip over
  const floor = low + (high - low) * contactShare;
  const contact: Point[] = [];
  for (let i = 0; i < positions.length; i += 3) if (positions[i + 1] <= floor) contact.push([positions[i], positions[i + 2]]);
  const hull = hullOf(contact);

  // Volume centroid: each triangle and the origin make a tetrahedron, signed by the way the triangle faces.
  let [volume, cx, cz] = [0, 0, 0];
  for (let i = 0; i < indices.length; i += 3) {
    const [a, b, c] = [indices[i] * 3, indices[i + 1] * 3, indices[i + 2] * 3];
    const signed = positions[a] * (positions[b + 1] * positions[c + 2] - positions[b + 2] * positions[c + 1])
      - positions[a + 1] * (positions[b] * positions[c + 2] - positions[b + 2] * positions[c])
      + positions[a + 2] * (positions[b] * positions[c + 1] - positions[b + 1] * positions[c]);
    volume += signed;
    cx += signed * (positions[a] + positions[b] + positions[c]);
    cz += signed * (positions[a + 2] + positions[b + 2] + positions[c + 2]);
  }
  if (Math.abs(volume) < 1e-12 || hull.length < 3) return false;
  const centre: Point = [cx / (4 * volume), cz / (4 * volume)];
  const margin = Math.max(maxX - minX, maxZ - minZ) * STAND_MARGIN_SHARE;
  // Inside a counter-clockwise outline: to the left of every edge, by the margin.
  return hull.every((from, i) => {
    const to = hull[(i + 1) % hull.length];
    const [ex, ez] = [to[0] - from[0], to[1] - from[1]];
    return (ex * (centre[1] - from[1]) - ez * (centre[0] - from[0])) / (Math.hypot(ex, ez) || 1) >= margin;
  });
}
