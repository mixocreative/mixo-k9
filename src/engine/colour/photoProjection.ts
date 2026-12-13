// The owner's photo of their own dog, laid over the model (spec §04B "Photos of the owner's dog"): where a
// photo sits in a view, the colour at a place in it, and the paint a photo gives the vertices that face the
// camera and are not hidden behind another part of the dog. Pure: the pixels and the camera arrive as numbers.
// A photo is ANCHORED TO THE DOG, in metres on the plane across the view through the dog's middle, not to the
// screen: the same project then lines up on a phone held upright and on a wide monitor, at any zoom.

export type Vec3 = [number, number, number];
/** A named look at the dog: from its front, its left side, its back, or from above. */
export type ViewName = 'front' | 'side' | 'back' | 'top';
export const VIEW_NAMES: readonly ViewName[] = ['side', 'front', 'back', 'top'];

/** Where a photo sits on its view's plane, metres: its middle from the dog's middle (`u` to screen right, `v` up), and its height. */
export interface PhotoPlace { u: number; v: number; height: number }
/** A box on screen, CSS pixels, y down. */
export interface ScreenRect { x: number; y: number; width: number; height: number }
/**
 * The camera as numbers: `viewProjection` is the 16 numbers that take a point to clip space (x' = x·m[0] +
 * y·m[4] + z·m[8] + m[12], and so on; w' from m[3], m[7], m[11], m[15]), `rect` the part of the screen it draws
 * into, `eye` where it stands.
 */
export interface CameraView { viewProjection: ArrayLike<number>; rect: ScreenRect; eye: Vec3 }
/** Decoded pixels: r, g, b, a bytes per pixel, rows from the top (an ImageData). */
export interface PhotoPixels { data: ArrayLike<number>; width: number; height: number }

// Screen right and screen up of each view, in the dog's axes (+X its left, +Y up, +Z forward; spec §03).
// From the side the camera stands on the dog's left, so its nose (+Z) is to screen left.
const VIEW_AXES: Record<ViewName, { right: Vec3; up: Vec3 }> = {
  front: { right: [1, 0, 0], up: [0, 1, 0] },
  back: { right: [-1, 0, 0], up: [0, 1, 0] },
  side: { right: [0, 0, -1], up: [0, 1, 0] },
  top: { right: [1, 0, 0], up: [0, 0, -1] },
};

/** A point on screen: x and y in CSS pixels, and its distance along the camera's line of sight (0 or less: behind the camera). */
export function projectPoint(view: CameraView, x: number, y: number, z: number): Vec3 {
  const m = view.viewProjection;
  const w = x * m[3] + y * m[7] + z * m[11] + m[15];
  const ndcX = (x * m[0] + y * m[4] + z * m[8] + m[12]) / w;
  const ndcY = (x * m[1] + y * m[5] + z * m[9] + m[13]) / w;
  return [view.rect.x + ((ndcX + 1) / 2) * view.rect.width, view.rect.y + ((1 - ndcY) / 2) * view.rect.height, w];
}

/**
 * Where a photo is on screen: the box round its four corners as this camera sees them.
 * Inputs: the camera, the view the photo belongs to, the dog's middle (metres), the photo's place, its width / height.
 * Trap: it is a true rectangle only while the camera looks along that view's axis; the viewport keeps it there
 * while a photo is shown (renderScene.ts `lockView`).
 */
export function placePhoto(view: CameraView, name: ViewName, middleM: Vec3, place: PhotoPlace, aspect: number): ScreenRect {
  const { right, up } = VIEW_AXES[name];
  const [xs, ys]: number[][] = [[], []];
  for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
    const corner = [0, 1, 2].map((axis) => middleM[axis] + right[axis] * (place.u + (a * place.height * aspect) / 2) + up[axis] * (place.v + (b * place.height) / 2));
    const [x, y] = projectPoint(view, corner[0], corner[1], corner[2]);
    xs.push(x);
    ys.push(y);
  }
  return { x: Math.min(...xs), y: Math.min(...ys), width: Math.max(...xs) - Math.min(...xs), height: Math.max(...ys) - Math.min(...ys) };
}

/**
 * The colour of a photo at a place: the mean of a small square (so one bright hair or a JPEG block does not
 * decide a coat colour), times the white balance. `u`, `v`: 0…1 across and down the photo. `radiusPx`: half the
 * square's side. Output: r, g, b as sRGB bytes, or null outside the photo.
 */
export function samplePhoto(pixels: PhotoPixels, u: number, v: number, radiusPx: number, balance: readonly number[] | null = null): Vec3 | null {
  if (!(u >= 0 && u <= 1 && v >= 0 && v <= 1)) return null;
  const [cx, cy] = [Math.min(pixels.width - 1, Math.floor(u * pixels.width)), Math.min(pixels.height - 1, Math.floor(v * pixels.height))];
  const sum = [0, 0, 0];
  let count = 0;
  for (let y = Math.max(0, cy - radiusPx); y <= Math.min(pixels.height - 1, cy + radiusPx); y++) {
    for (let x = Math.max(0, cx - radiusPx); x <= Math.min(pixels.width - 1, cx + radiusPx); x++) {
      const at = (y * pixels.width + x) * 4;
      for (let channel = 0; channel < 3; channel++) sum[channel] += pixels.data[at + channel];
      count++;
    }
  }
  return sum.map((total, channel) => Math.min(255, Math.round((total / count) * (balance?.[channel] ?? 1)))) as Vec3;
}

/**
 * White balance from a spot the owner says is neutral (white fur in shade, a grey wall): the gain per channel
 * that makes that spot grey of the same brightness. A black spot says nothing: no change.
 */
export function balanceFrom(neutral: readonly number[]): Vec3 {
  const mean = (neutral[0] + neutral[1] + neutral[2]) / 3;
  return neutral.map((value) => (value > 0 ? mean / value : 1)) as Vec3;
}

/** What a photo gives the dog: for each vertex it reaches, a colour (sRGB bytes) and how strongly (0…1). */
export interface PhotoPaint { vertices: number[]; rgb: number[]; weight: number[] }

/** How squarely a surface must face the camera to take any colour, and to take it fully (cosine of the angle). */
const FACING_NONE = 0.2;
const FACING_FULL = 0.6;
/** The photo fades out over this share of its size at its edges, so a projection leaves no hard rectangle. */
const EDGE_FADE = 0.04;
/** The hidden-surface grid: this many cells across the view, and how much further than the nearest surface a vertex may be and still count as on it. */
const DEPTH_CELLS = 512;
const DEPTH_SLACK = 0.01;

/**
 * Input: the dog as posed on screen (positions in metres, triangles), the camera, the photo's box on screen
 * (placePhoto), its pixels and white balance. Output: the paint for every vertex that is inside the photo,
 * faces the camera and is the nearest surface there. No side effects.
 * How "nearest" is known: every triangle is drawn into a coarse depth grid, as a graphics card would; a vertex
 * much further away than the grid's depth at its own place is behind something (the far legs, the far ear).
 */
export function projectPhoto(mesh: { positions: Float32Array; indices: Uint32Array }, view: CameraView, photo: ScreenRect, pixels: PhotoPixels, balance: readonly number[] | null): PhotoPaint {
  const { positions, indices } = mesh;
  const count = positions.length / 3;
  const screen = new Float32Array(count * 3);
  for (let vertex = 0; vertex < count; vertex++) screen.set(projectPoint(view, positions[vertex * 3], positions[vertex * 3 + 1], positions[vertex * 3 + 2]), vertex * 3);

  // The depth grid over the camera's part of the screen, and each vertex's normal (the sum of its triangles').
  const cell = Math.max(view.rect.width, view.rect.height) / DEPTH_CELLS;
  const [columns, rows] = [Math.ceil(view.rect.width / cell), Math.ceil(view.rect.height / cell)];
  const depth = new Float32Array(columns * rows).fill(Infinity);
  const normals = new Float32Array(count * 3);
  for (let t = 0; t < indices.length; t += 3) {
    const [a, b, c] = [indices[t], indices[t + 1], indices[t + 2]];
    const [ux, uy, uz] = [positions[b * 3] - positions[a * 3], positions[b * 3 + 1] - positions[a * 3 + 1], positions[b * 3 + 2] - positions[a * 3 + 2]];
    const [vx, vy, vz] = [positions[c * 3] - positions[a * 3], positions[c * 3 + 1] - positions[a * 3 + 1], positions[c * 3 + 2] - positions[a * 3 + 2]];
    const normal = [uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx];
    for (const vertex of [a, b, c]) for (let axis = 0; axis < 3; axis++) normals[vertex * 3 + axis] += normal[axis];

    if (screen[a * 3 + 2] <= 0 || screen[b * 3 + 2] <= 0 || screen[c * 3 + 2] <= 0) continue; // behind the camera
    // The triangle in grid cells, filled by the usual edge test; its depth is mixed from its corners'.
    const [ax, ay, bx, by, cx, cy] = [a, b, c].flatMap((vertex) => [(screen[vertex * 3] - view.rect.x) / cell, (screen[vertex * 3 + 1] - view.rect.y) / cell]);
    const area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
    if (area === 0) continue;
    const [x0, x1] = [Math.max(0, Math.floor(Math.min(ax, bx, cx))), Math.min(columns - 1, Math.ceil(Math.max(ax, bx, cx)))];
    const [y0, y1] = [Math.max(0, Math.floor(Math.min(ay, by, cy))), Math.min(rows - 1, Math.ceil(Math.max(ay, by, cy)))];
    for (let y = y0; y <= y1; y++) {
      for (let x = x0; x <= x1; x++) {
        const [px, py] = [x + 0.5, y + 0.5];
        const wa = ((bx - px) * (cy - py) - (by - py) * (cx - px)) / area;
        const wb = ((cx - px) * (ay - py) - (cy - py) * (ax - px)) / area;
        const wc = 1 - wa - wb;
        // A little outside still counts: a cell whose middle just misses a thin triangle would be a hole in the grid.
        if (wa < -0.5 || wb < -0.5 || wc < -0.5) continue;
        const [ka, kb, kc] = [Math.max(0, wa), Math.max(0, wb), Math.max(0, wc)];
        const z = (ka * screen[a * 3 + 2] + kb * screen[b * 3 + 2] + kc * screen[c * 3 + 2]) / (ka + kb + kc);
        const at = y * columns + x;
        if (z < depth[at]) depth[at] = z;
      }
    }
  }

  const paint: PhotoPaint = { vertices: [], rgb: [], weight: [] };
  const ramp = (from: number, to: number, value: number) => Math.min(1, Math.max(0, (value - from) / (to - from)));
  for (let vertex = 0; vertex < count; vertex++) {
    const [sx, sy, w] = [screen[vertex * 3], screen[vertex * 3 + 1], screen[vertex * 3 + 2]];
    const [u, v] = [(sx - photo.x) / photo.width, (sy - photo.y) / photo.height];
    if (w <= 0 || !(u >= 0 && u <= 1 && v >= 0 && v <= 1)) continue;
    const [gx, gy] = [Math.floor((sx - view.rect.x) / cell), Math.floor((sy - view.rect.y) / cell)];
    if (gx < 0 || gy < 0 || gx >= columns || gy >= rows || w > depth[gy * columns + gx] * (1 + DEPTH_SLACK)) continue;
    const toEye = [0, 1, 2].map((axis) => view.eye[axis] - positions[vertex * 3 + axis]);
    const [nx, ny, nz] = [normals[vertex * 3], normals[vertex * 3 + 1], normals[vertex * 3 + 2]];
    const facing = (nx * toEye[0] + ny * toEye[1] + nz * toEye[2]) / (Math.hypot(nx, ny, nz) * Math.hypot(toEye[0], toEye[1], toEye[2]) || 1);
    const weight = ramp(FACING_NONE, FACING_FULL, facing) * ramp(0, EDGE_FADE, Math.min(u, 1 - u, v, 1 - v));
    const colour = weight > 0.02 ? samplePhoto(pixels, u, v, 1, balance) : null;
    if (!colour) continue;
    paint.vertices.push(vertex);
    paint.rgb.push(...colour);
    paint.weight.push(weight);
  }
  return paint;
}

/** Lays a photo's paint over the paint there is (r, g, b, a bytes per vertex, changed in place), each vertex by its weight. Output: the vertices changed. */
export function applyPhotoPaint(dense: Uint8Array, paint: PhotoPaint): number[] {
  paint.vertices.forEach((vertex, n) => {
    const [at, weight] = [vertex * 4, paint.weight[n]];
    const had = dense[at + 3] / 255;
    // Over bare coat the photo's colour comes in whole, at its weight; over paint the two are mixed.
    const mix = had === 0 ? 1 : weight;
    for (let channel = 0; channel < 3; channel++) dense[at + channel] = Math.round(dense[at + channel] + (paint.rgb[n * 3 + channel] - dense[at + channel]) * mix);
    dense[at + 3] = Math.round((had + (1 - had) * weight) * 255);
  });
  return paint.vertices;
}
