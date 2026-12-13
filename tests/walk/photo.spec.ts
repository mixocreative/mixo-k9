// The owner's photo of their own dog, end to end in a real browser (spec §04B "Photos of the owner's dog"):
// a photo is added for the side view and laid over the dog, a colour is picked from it, its colours are
// projected onto the dog, it is kept through a reload, and the projected colours are read back OUT OF the
// exported 3MF, on the side the camera saw and not on the other. And nothing about it leaves the browser.
// The fixture photo is no dog: its left half is magenta and its right half green, colours no coat has.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { expect, test } from '@playwright/test';
import { readThreeMf } from '../../src/engine/export/readThreeMf';

const PHOTO = fileURLToPath(new URL('./photo-side-halves.jpg', import.meta.url));
const rgb = (hex: string) => [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16));
const isMagenta = (hex: string) => { const [r, g, b] = rgb(hex); return r > 170 && g < 90 && b > 130; };
const isGreen = (hex: string) => { const [r, g, b] = rgb(hex); return r < 100 && g > 150 && b < 110; };

test('a photo is laid over the dog, gives the brush a colour, paints the side it shows, and stays on the device', async ({ page, baseURL }, testInfo) => {
  const touch = testInfo.project.use.hasTouch === true;
  const pageErrors: string[] = [];
  page.on('pageerror', (error) => pageErrors.push(error.message));
  // Every request the page makes once a photo exists. The privacy rule: same site, GET, or the browser's own data: and blob: reads.
  const sent: string[] = [];
  const ui = (handle: string) => page.locator(`[data-ui="${handle}"]`);
  const press = (handle: string) => (touch ? ui(handle).tap() : ui(handle).click());
  const openPaint = async () => {
    await page.goto('./');
    await expect(ui('viewport.canvas')).toHaveAttribute('data-state', 'dog', { timeout: 60_000 });
    // The markings below are placed for the Labrador's proportions; the list's first breed is whichever sorts first.
    const labrador = ui('breed.choice.labrador-placeholder');
    if ((await labrador.count()) > 0 && (await labrador.getAttribute('aria-pressed')) !== 'true') {
      await (touch ? labrador.tap() : labrador.click());
      await expect(labrador).toHaveAttribute('aria-pressed', 'true', { timeout: 60_000 });
    }
    await press('shell.steps.colour');
    await press('colour.go.colour.paint');
    await expect(ui('colour.paint.loading')).toHaveCount(0, { timeout: 60_000 });
  };

  await openPaint();
  await expect(ui('photos.privacy')).toBeVisible();
  await expect(ui('viewport.photo')).toHaveCount(0);
  page.on('request', (request) => {
    const url = request.url();
    if (!/^(data|blob):/.test(url) && !(url.startsWith(new URL(baseURL!).origin) && request.method() === 'GET')) sent.push(`${request.method()} ${url.slice(0, 80)}`);
  });

  // ---- add the photo for the side view: it shows at once ----
  await press('photos.view.side');
  await ui('photos.file').setInputFiles(PHOTO);
  await expect(ui('viewport.photo')).toBeVisible();
  await ui('photos.opacity').fill('0.8');

  // ---- pick a colour from it: the photo's left half is magenta ----
  // The photo is centred on the dog, which is framed in the part of the view the controls leave free.
  const canvas = (await ui('viewport.canvas').boundingBox())!;
  const controls = (await ui('colour.paint.controls').boundingBox())!;
  const sheet = controls.y > canvas.y + canvas.height / 2;
  const view = { width: canvas.width, height: sheet ? controls.y - canvas.y : canvas.height };
  const spot = { x: canvas.x + view.width / 2 - Math.min(view.width, view.height) * 0.12, y: canvas.y + view.height / 2 };
  await ui('photos.pick').scrollIntoViewIfNeeded();
  await press('photos.pick');
  await expect(ui('viewport.photo')).toHaveAttribute('data-tool', 'pick');
  await (touch ? page.touchscreen.tap(spot.x, spot.y) : page.mouse.click(spot.x, spot.y));
  await expect(ui('viewport.photo')).toHaveAttribute('data-tool', 'none');
  expect(isMagenta(await ui('colour.paint.colour').inputValue()), 'the brush took the photo\'s colour').toBe(true);

  // ---- project the photo onto the dog: one step that Undo takes back and Redo returns ----
  await expect(ui('colour.paint.clear')).toHaveCount(0);
  await press('photos.project');
  await expect(ui('colour.paint.clear'), 'the photo painted the dog').toBeVisible();
  await press('colour.paint.undo');
  await expect(ui('colour.paint.clear')).toHaveCount(0);
  await press('colour.paint.redo');
  await expect(ui('colour.paint.clear')).toBeVisible();

  // ---- white balance: a spot is taken as neutral, and can be given back ----
  await press('photos.balance');
  await (touch ? page.touchscreen.tap(spot.x, spot.y) : page.mouse.click(spot.x, spot.y));
  await expect(ui('photos.balanceOff')).toBeVisible();

  // ---- the photo is in the autosave: still there after a reload, and not shown until asked ----
  await openPaint();
  await expect(ui('viewport.photo')).toHaveCount(0);
  await expect(ui('photos.show')).toBeVisible();
  await expect(ui('photos.balanceOff')).toHaveCount(0); // hidden with the photo
  await press('photos.show');
  await expect(ui('viewport.photo')).toBeVisible();
  await press('colour.paint.primary'); // Done

  // ---- full colour 3MF: the photo's colours are in the file, on the dog's left side only ----
  await press('shell.steps.export.setup');
  await expect(ui('viewport.photo'), 'leaving the step takes the photo off the dog').toHaveCount(0);
  await press('export.setup.profile.fullColour');
  await press('export.setup.primary');
  await expect(ui('export.result.label')).toHaveAttribute('data-label', 'printable', { timeout: 200_000 });
  const [download] = await Promise.all([page.waitForEvent('download'), press('export.result.download')]);
  const file = readThreeMf(new Uint8Array(readFileSync(await download.path())));
  // Millimetres, facing +z, the dog's left at +x (spec §03). From the side the camera stands on its left with
  // the nose to screen left: the photo's magenta half lies on the front of the dog, the green on the rear.
  const at = (test: (hex: string) => boolean) => [...file.indices].flatMap((vertex, corner) => (test(file.cornerColours![corner]) ? [[file.positions[vertex * 3], file.positions[vertex * 3 + 2]]] : []));
  const [magenta, green] = [at(isMagenta), at(isGreen)];
  const mean = (points: number[][], axis: number) => points.reduce((sum, point) => sum + point[axis], 0) / points.length;
  expect(magenta.length, 'magenta corners in the file').toBeGreaterThan(500);
  expect(green.length, 'green corners in the file').toBeGreaterThan(500);
  expect(mean(magenta, 1), 'magenta is in front of green').toBeGreaterThan(mean(green, 1) + 50);
  // The far side was hidden from the camera: next to nothing of the photo is on it.
  const far = [...magenta, ...green].filter(([x]) => x < -15).length;
  expect(far / (magenta.length + green.length), 'share of photo colour on the hidden side').toBeLessThan(0.02);

  expect(sent, 'nothing about the photo left the browser').toEqual([]);
  expect(pageErrors).toEqual([]);
});
