import { expect, test } from 'vitest';
import { makeBox } from '../export/testMeshes';
import { applyPhotoPaint, balanceFrom, placePhoto, projectPhoto, projectPoint, samplePhoto, type CameraView, type PhotoPixels } from './photoProjection';

/**
 * A camera on the +Z axis, `distance` from the origin, looking at it (the Front view): a point's x and y are
 * divided by its distance from the camera, with `focal` screen-halves per unit of that ratio.
 */
function frontCamera(distance: number, focal = 2): CameraView {
  // Row vectors, as the viewport gives them: x' = x·focal, y' = y·focal, w' = distance − z.
  const viewProjection = [focal, 0, 0, 0, 0, focal, 0, 0, 0, 0, 1, -1, 0, 0, 0, distance];
  return { viewProjection, rect: { x: 100, y: 50, width: 400, height: 400 }, eye: [0, 0, distance] };
}

/** A photo whose left half is red and right half blue, `size` pixels square. */
function halves(size: number): PhotoPixels {
  const data = new Uint8ClampedArray(size * size * 4);
  for (let at = 0; at < data.length; at += 4) data.set((at / 4) % size < size / 2 ? [255, 0, 0, 255] : [0, 0, 255, 255], at);
  return { data, width: size, height: size };
}

test('a point lands on screen where the camera sees it, y down, with its distance', () => {
  const camera = frontCamera(4);
  expect(projectPoint(camera, 0, 0, 0)).toEqual([300, 250, 4]); // the middle of the camera's part of the screen
  const [x, y, depth] = projectPoint(camera, 1, 1, 2); // up and to the right, nearer: 1 × 2 / 2 = the edge
  expect([x, y, depth]).toEqual([500, 50, 2]);
  expect(projectPoint(camera, 0, 0, 5)[2]).toBeLessThan(0); // behind the camera
});

test('a photo sits on the dog, not on the screen: its box follows the camera, and each view has its own right and up', () => {
  const place = { u: 0.5, v: 0, height: 1 };
  // 1 m tall, twice as wide, its middle half a metre to screen right of the dog's middle.
  expect(placePhoto(frontCamera(4), 'front', [0, 0, 0], place, 2)).toEqual({ x: 250, y: 200, width: 200, height: 100 });
  // Twice as near, twice as big, about the same middle of the dog.
  expect(placePhoto(frontCamera(2), 'front', [0, 0, 0], place, 2)).toEqual({ x: 200, y: 150, width: 400, height: 200 });
  // From the back, screen right is the dog's right (−X): seen by the FRONT camera that box is on the other side.
  expect(placePhoto(frontCamera(4), 'back', [0, 0, 0], place, 2).x).toBe(150);
});

test('a colour is the mean of a small area, and outside the photo there is none', () => {
  const pixels = halves(8);
  expect(samplePhoto(pixels, 0.1, 0.5, 1)).toEqual([255, 0, 0]);
  expect(samplePhoto(pixels, 0.9, 0.5, 1)).toEqual([0, 0, 255]);
  // On the border the 3 × 3 square holds two blue columns and one red.
  expect(samplePhoto(pixels, 0.5, 0.5, 1)).toEqual([85, 0, 170]);
  expect(samplePhoto(pixels, 1.2, 0.5, 1)).toBeNull();
  expect(samplePhoto(pixels, Number.NaN, 0.5, 1)).toBeNull();
});

test('white balance makes the chosen spot grey and keeps its brightness', () => {
  const warm = [200, 160, 120]; // white fur under a lamp
  const balance = balanceFrom(warm);
  expect(warm.map((value, channel) => Math.round(value * balance[channel]))).toEqual([160, 160, 160]);
  expect(samplePhoto({ data: [200, 160, 120, 255], width: 1, height: 1 }, 0.5, 0.5, 0, balance)).toEqual([160, 160, 160]);
  expect(balanceFrom([0, 0, 0])).toEqual([1, 1, 1]);
});

test('a photo paints the faces turned to the camera and nothing behind them', () => {
  // A box in front of the camera: its z = max face looks at the camera, its z = min face is hidden behind it.
  const box = makeBox([-0.5, -0.5, -0.5], [0.5, 0.5, 0.5]);
  const camera = frontCamera(4);
  const photo = placePhoto(camera, 'front', [0, 0, 0], { u: 0, v: 0, height: 4 }, 1); // far larger than the box: no edge fade on it
  const paint = projectPhoto(box, camera, photo, halves(64), null);
  // Vertices 4 to 7 are the near face (testMeshes.ts). The far four are behind it; a box corner's own normal
  // also leans away from the camera there.
  expect(paint.vertices).toEqual([4, 5, 6, 7]);
  // The photo's left half is red: the near face's corners at screen left (x = −0.5) take red, the others blue.
  const colourOf = (vertex: number) => paint.rgb.slice(paint.vertices.indexOf(vertex) * 3, paint.vertices.indexOf(vertex) * 3 + 3);
  expect(colourOf(4)).toEqual([255, 0, 0]);
  expect(colourOf(5)).toEqual([0, 0, 255]);
  paint.weight.forEach((weight) => expect(weight).toBeGreaterThan(0));

  // A second, smaller box behind the first is wholly hidden by it: it takes nothing, though it faces the camera too.
  const behind = makeBox([-0.25, -0.25, -3], [0.25, 0.25, -2]);
  const both = { positions: Float32Array.from([...box.positions, ...behind.positions]), indices: Uint32Array.from([...box.indices, ...Array.from(behind.indices, (index) => index + 8)]) };
  expect(projectPhoto(both, camera, photo, halves(64), null).vertices).toEqual([4, 5, 6, 7]);

  // Outside the photo nothing is painted.
  const small = placePhoto(camera, 'front', [3, 0, 0], { u: 0, v: 0, height: 0.5 }, 1);
  expect(projectPhoto(box, camera, small, halves(64), null).vertices).toEqual([]);
});

test('photo paint comes in whole over bare coat and is mixed into paint that is there', () => {
  const dense = new Uint8Array(8);
  dense.set([0, 0, 0, 255], 4); // vertex 1 is painted black
  expect(applyPhotoPaint(dense, { vertices: [0, 1], rgb: [200, 100, 50, 200, 100, 50], weight: [0.5, 0.5] })).toEqual([0, 1]);
  expect(Array.from(dense)).toEqual([200, 100, 50, 128, 100, 50, 25, 255]);
});
