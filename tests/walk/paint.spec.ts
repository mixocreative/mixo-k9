// Hand painting end to end in a real browser (DECISIONS D-COLOUR-1): a coat with its pattern, then markings no
// preset has (one white paw, a white star on the chest) painted with a real pointer, kept through a reload,
// exported as a full-colour 3MF, and read back OUT OF THE FILE: the white is there, where it was painted.
import { readFileSync } from 'node:fs';
import { expect, test } from '@playwright/test';
import { readThreeMf } from '../../src/engine/export/readThreeMf';

/** True for a colour near white (the paint), which no coat colour of the black-and-tan dog is. */
const isWhite = (hex: string) => [1, 3, 5].every((at) => parseInt(hex.slice(at, at + 2), 16) > 200);

test('a white paw and a chest star are painted by hand, survive a reload, and are in the exported 3MF', async ({ page }, testInfo) => {
  const touch = testInfo.project.use.hasTouch === true;
  const pageErrors: string[] = [];
  page.on('pageerror', (error) => pageErrors.push(error.message));
  const ui = (handle: string) => page.locator(`[data-ui="${handle}"]`);
  const press = (handle: string) => (touch ? ui(handle).tap() : ui(handle).click());
  const open = async () => {
    await page.goto('./');
    await expect(ui('viewport.canvas')).toHaveAttribute('data-state', 'dog', { timeout: 60_000 });
    // The markings below are placed for the Labrador's proportions; the list's first breed is whichever sorts first.
    const labrador = ui('breed.choice.labrador-placeholder');
    if ((await labrador.count()) > 0 && (await labrador.getAttribute('aria-pressed')) !== 'true') {
      await (touch ? labrador.tap() : labrador.click());
      await expect(labrador).toHaveAttribute('aria-pressed', 'true', { timeout: 60_000 });
    }
    await press('shell.steps.colour');
  };
  const openPaint = async () => {
    await press('colour.go.colour.paint');
    // The paint lives on the detail mesh, which arrives behind the preview.
    await expect(ui('colour.paint.loading')).toHaveCount(0, { timeout: 60_000 });
  };

  await open();
  // A coat that brings its pattern: black with tan points.
  await press('colour.swatch.coat-black-and-tan');
  await expect(ui('colour.pattern.pattern-tan-points')).toHaveAttribute('aria-pressed', 'true');
  await openPaint();
  await ui('colour.paint.colour').fill('#ffffff');
  await ui('colour.paint.softness').fill('0');
  await press('colour.paint.view.front');

  // Where the dog is on screen: the middle of the part of the view the controls leave free. From the front
  // that is its lower chest; its front paws stand below, either side.
  const canvas = (await ui('viewport.canvas').boundingBox())!;
  const controls = (await ui('colour.paint.controls').boundingBox())!;
  const sheet = controls.y > canvas.y + canvas.height / 2; // narrow: the controls are a sheet across the bottom
  const view = { x: canvas.x, y: canvas.y, width: canvas.width, height: sheet ? controls.y - canvas.y : canvas.height };
  const centre = { x: view.x + view.width / 2, y: view.y + view.height / 2 };
  const reach = Math.min(view.width, view.height);

  // ---- one white paw: this side only ----
  await ui('colour.paint.symmetry').uncheck();
  await ui('colour.paint.size').fill('1.5');
  // Dabs in rows from the floor up, left of the middle, until one lands on the dog: the first is a paw.
  // On a phone each dab is a real one-finger tap.
  const dab = (x: number, y: number) => (touch ? page.touchscreen.tap(x, y) : page.mouse.click(x, y));
  for (let y = centre.y + reach * 0.47; y > centre.y + reach * 0.12 && (await ui('colour.paint.clear').count()) === 0; y -= 6) {
    for (let x = centre.x - reach * 0.03; x > centre.x - reach * 0.3; x -= 6) await dab(x, y);
  }
  await expect(ui('colour.paint.clear'), 'a dab landed on the dog').toBeVisible();

  // ---- a star on the chest: both sides at once, drawn with a drag ----
  await ui('colour.paint.symmetry').check();
  await ui('colour.paint.size').fill('1');
  const chest = { x: centre.x, y: centre.y - reach * 0.05 };
  const arm = reach * 0.035;
  for (const [dx, dy] of [[1, 0], [0.5, 0.87], [-0.5, 0.87]]) {
    await page.mouse.move(chest.x, chest.y);
    await page.mouse.down();
    await page.mouse.move(chest.x + dx * arm, chest.y + dy * arm, { steps: 4 });
    await page.mouse.move(chest.x - dx * arm, chest.y - dy * arm, { steps: 8 });
    await page.mouse.up();
  }
  // Undo takes the last ray of the star off and Redo puts it back: each stroke is one step.
  await press('colour.paint.undo');
  await press('colour.paint.redo');

  // ---- the paint is in the autosave: the same dog after a reload ----
  await open();
  await expect(ui('colour.swatch.coat-black-and-tan')).toHaveAttribute('aria-pressed', 'true');
  await openPaint();
  await expect(ui('colour.paint.clear'), 'the paint came back with the project').toBeVisible();
  await press('colour.paint.primary'); // Done

  // ---- full colour, 3MF, and what the file holds ----
  await press('shell.steps.export.setup');
  await press('export.setup.profile.fullColour');
  await expect(ui('export.setup.format.3mf')).toHaveAttribute('aria-pressed', 'true');
  await press('export.setup.primary');
  await expect(ui('export.result.label')).toHaveAttribute('data-label', 'printable', { timeout: 200_000 });
  await expect(ui('export.result.coloured')).toHaveAttribute('data-coloured', 'true');
  const [download] = await Promise.all([page.waitForEvent('download'), press('export.result.download')]);
  expect(download.suggestedFilename()).toMatch(/\.3mf$/);
  const file = readThreeMf(new Uint8Array(readFileSync(await download.path())));
  expect(file.cornerColours).toHaveLength(file.indices.length);

  // The file is in millimetres, the dog standing on y = 0, facing +z, its left at +x (spec §03).
  const axis = (n: number) => file.positions.filter((_, i) => i % 3 === n);
  // reduce, not Math.max(...): a detail mesh has more numbers than a call can take arguments.
  const most = (values: Float32Array) => values.reduce((a, b) => Math.max(a, b), -Infinity);
  const [height, front] = [most(axis(1)), most(axis(2))];
  const white = [...file.indices].flatMap((vertex, corner) => (isWhite(file.cornerColours![corner]) ? [[file.positions[vertex * 3], file.positions[vertex * 3 + 1], file.positions[vertex * 3 + 2]]] : []));
  const paw = white.filter(([, y]) => y < height * 0.15);
  const star = white.filter(([, y, z]) => y > height * 0.3 && y < height * 0.8 && z > front * 0.4);
  expect(paw.length, 'white corners on a paw').toBeGreaterThan(3);
  // One paw: every white corner near the floor is on the same side of the dog.
  expect(new Set(paw.map(([x]) => Math.sign(x))).size, 'the white paw is on one side only').toBe(1);
  expect(star.length, 'white corners on the chest').toBeGreaterThan(3);
  // The star was painted on both sides at once.
  expect(new Set(star.map(([x]) => Math.sign(x))).size, 'the star crosses the middle').toBeGreaterThan(1);
  // And the coat under the paint is in the file too: black, and the pattern's tan.
  const colours = new Set(file.cornerColours);
  expect(colours.size, 'coat, pattern and paint blend into many colours').toBeGreaterThan(20);
  expect(pageErrors).toEqual([]);
});
