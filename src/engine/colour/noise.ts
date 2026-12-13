// Seeded 3D value noise for the coat patterns (stencil.ts): the same point and seed always give the same
// value, on the page, in the export worker and in Node, so a pattern is the same dog everywhere.
// Trap: integer maths only in the hash (Math.imul). A float hash (sin of a big number) differs between engines.

function hashLattice(x: number, y: number, z: number, seed: number): number {
  let h = Math.imul(x, 0x27d4eb2d) ^ Math.imul(y, 0x165667b1) ^ Math.imul(z, 0x9e3779b1) ^ Math.imul(seed, 0x85ebca6b);
  h = Math.imul(h ^ (h >>> 15), 0x2c1b3c6d);
  h = Math.imul(h ^ (h >>> 12), 0x297a2d39);
  return ((h ^ (h >>> 15)) >>> 0) / 0xffffffff;
}

const fade = (t: number) => t * t * (3 - 2 * t);

/** Smooth noise in 0…1 with features about one unit across. */
export function valueNoise(x: number, y: number, z: number, seed: number): number {
  const [ix, iy, iz] = [Math.floor(x), Math.floor(y), Math.floor(z)];
  const [fx, fy, fz] = [fade(x - ix), fade(y - iy), fade(z - iz)];
  const at = (dx: number, dy: number, dz: number) => hashLattice(ix + dx, iy + dy, iz + dz, seed);
  const along = (dy: number, dz: number) => at(0, dy, dz) + (at(1, dy, dz) - at(0, dy, dz)) * fx;
  const low = along(0, 0) + (along(1, 0) - along(0, 0)) * fy;
  const high = along(0, 1) + (along(1, 1) - along(0, 1)) * fy;
  return low + (high - low) * fz;
}

/** `octaves` layers of valueNoise, each twice as fine and half as strong; still 0…1. */
export function fractalNoise(x: number, y: number, z: number, seed: number, octaves: number): number {
  let [sum, weight, total] = [0, 1, 0];
  for (let octave = 0; octave < octaves; octave++, weight /= 2) {
    sum += valueNoise(x * 2 ** octave, y * 2 ** octave, z * 2 ** octave, seed + octave * 101) * weight;
    total += weight;
  }
  return sum / total;
}
