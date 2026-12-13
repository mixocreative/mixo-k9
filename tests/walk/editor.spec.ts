// The editor end to end in a real browser (Gate B): the dog loads, a fit slider moves it, a pose is applied,
// Export runs the worker and the result says Printable with a file to download, also with swapped ears and
// tail; a project survives a reload (autosave) and a save-and-open round trip.
// The stage walk proves every key moves; this file proves the keys make a dog and a file.
import { readFileSync } from 'node:fs';
import { expect, test, type Page } from '@playwright/test';

const STL_HEADER_BYTES = 84;
const STL_TRIANGLE_BYTES = 50;

function editor(page: Page, touch: boolean) {
  const ui = (handle: string) => page.locator(`[data-ui="${handle}"]`);
  return {
    ui,
    press: (handle: string) => (touch ? ui(handle).tap() : ui(handle).click()),
    async open() {
      await page.goto('./');
      await expect(ui('viewport.canvas')).toHaveAttribute('data-state', 'dog', { timeout: 60_000 });
    },
    /** Presses Export and waits for the result. Output: the label on screen, `printable` or `failed`. */
    async exportDog() {
      await this.press('shell.steps.export.setup');
      await this.press('export.setup.primary');
      // A folded dog is rebuilt, which is the slow case: tens of seconds in a headless browser.
      await expect(ui('export.result.label')).toBeVisible({ timeout: 200_000 });
      return ui('export.result.label').getAttribute('data-label');
    },
  };
}

test('a fitted, standing dog exports a Printable STL and downloads it', async ({ page }, testInfo) => {
  const pageErrors: string[] = [];
  page.on('pageerror', (error) => pageErrors.push(error.message));
  const app = editor(page, testInfo.project.use.hasTouch === true);
  await app.open();

  await app.press('shell.steps.fit');
  const heightBefore = await app.ui('fit.shoulderHeight').innerText();
  // Leg length, because it must move the shoulder height readout.
  const slider = app.ui('fit.slider.fit.leg-length');
  await slider.fill('1');
  await expect(slider).toHaveValue('1');
  await expect(app.ui('fit.shoulderHeight')).not.toHaveText(heightBefore);

  await app.press('shell.steps.pose');
  await app.press('pose.preset.stand');
  await expect(app.ui('pose.preset.stand')).toHaveAttribute('aria-pressed', 'true');

  expect(await app.exportDog()).toBe('printable');
  await expect(app.ui('export.result.label')).toHaveText('Printable');
  const [download] = await Promise.all([page.waitForEvent('download'), app.press('export.result.download')]);
  expect(download.suggestedFilename()).toMatch(/\.stl$/);
  // A binary STL says how many triangles it holds, and its size must agree: a whole file, not a stub.
  const stl = readFileSync(await download.path());
  const triangles = stl.readUInt32LE(STL_HEADER_BYTES - 4);
  expect(triangles).toBeGreaterThan(1000);
  expect(stl.byteLength).toBe(STL_HEADER_BYTES + triangles * STL_TRIANGLE_BYTES);
  expect(pageErrors).toEqual([]);
});

// DECISIONS D-SELF-2: sitting folds the skin into itself (thigh into belly, the knee and hock creases), so the
// worker rebuilds the dog as one solid (spec §07 "Posed self-intersection") and the result says at what voxel.
// This is the Gate B pass condition (BUILD-PLAN P1) and the one browser proof that the Manifold WASM loads
// from the built site: every other test of the rebuild runs in Node, where the file is found without help.
test('a sitting dog is rebuilt as one solid: Printable, and it downloads', async ({ page }, testInfo) => {
  test.setTimeout(240_000);
  const pageErrors: string[] = [];
  page.on('pageerror', (error) => pageErrors.push(error.message));
  const app = editor(page, testInfo.project.use.hasTouch === true);
  await app.open();
  await app.press('shell.steps.pose');
  await app.press('pose.preset.sit');

  expect(await app.exportDog()).toBe('printable');
  await expect(app.ui('export.result.label')).toHaveText('Printable');
  await expect(app.ui('export.result.reasons')).toHaveCount(0);
  await expect(app.ui('export.result.rebuilt')).toContainText(/\d\.\d\d mm/);
  const [download] = await Promise.all([page.waitForEvent('download'), app.press('export.result.download')]);
  const stl = readFileSync(await download.path());
  const triangles = stl.readUInt32LE(STL_HEADER_BYTES - 4);
  expect(triangles).toBeGreaterThan(1000);
  expect(stl.byteLength).toBe(STL_HEADER_BYTES + triangles * STL_TRIANGLE_BYTES);
  expect(pageErrors).toEqual([]);
});

// DECISIONS D-PARTS-1, D-PARTS-2: a swapped ear is a second solid pushed into the body where its own ear was
// cut off, so the worker always rebuilds such a dog as one solid, standing or not. "Rebuilt at" on a standing
// dog is therefore the proof that the part reached the file; the choice also survives a reload (autosave).
test('a dog with erect ears and a curled tail exports a Printable STL and downloads it', async ({ page }, testInfo) => {
  test.setTimeout(240_000);
  const pageErrors: string[] = [];
  page.on('pageerror', (error) => pageErrors.push(error.message));
  const app = editor(page, testInfo.project.use.hasTouch === true);
  await app.open();
  await app.press('shell.steps.fit');
  await expect(app.ui('fit.part.ear.own')).toHaveAttribute('aria-pressed', 'true');
  await app.press('fit.part.ear.ear-erect');
  await app.press('fit.part.tail.tail-curled');
  await expect(app.ui('fit.part.ear.ear-erect')).toHaveAttribute('aria-pressed', 'true');
  await expect(app.ui('fit.part.ear.own')).toHaveAttribute('aria-pressed', 'false');

  await app.open();
  await app.press('shell.steps.fit');
  await expect(app.ui('fit.part.ear.ear-erect')).toHaveAttribute('aria-pressed', 'true');
  await expect(app.ui('fit.part.tail.tail-curled')).toHaveAttribute('aria-pressed', 'true');
  // For a person to look at (test-results/): the parts are fetched and fitted a moment after the dog shows.
  await page.waitForTimeout(2_000);
  await page.screenshot({ path: testInfo.outputPath('parts-on-the-dog.png') });

  expect(await app.exportDog()).toBe('printable');
  await expect(app.ui('export.result.rebuilt')).toContainText(/\d\.\d\d mm/);
  const [download] = await Promise.all([page.waitForEvent('download'), app.press('export.result.download')]);
  expect(download.suggestedFilename()).toMatch(/\.stl$/);
  const stl = readFileSync(await download.path());
  const triangles = stl.readUInt32LE(STL_HEADER_BYTES - 4);
  expect(triangles).toBeGreaterThan(1000);
  expect(stl.byteLength).toBe(STL_HEADER_BYTES + triangles * STL_TRIANGLE_BYTES);
  expect(pageErrors).toEqual([]);
});

test('a project survives a reload, and a saved file opens again', async ({ page }, testInfo) => {
  const app = editor(page, testInfo.project.use.hasTouch === true);
  await app.open();
  await app.press('shell.steps.fit');
  const slider = page.locator('[data-ui^="fit.slider."]').first();
  await slider.fill('-0.6');

  // Autosave: the same dog after a reload.
  await app.open();
  await app.press('shell.steps.fit');
  await expect(slider).toHaveValue('-0.6');

  // Save, start a new dog, open the saved file: the value is back.
  const [download] = await Promise.all([page.waitForEvent('download'), app.press('shell.save')]);
  const saved = await download.path();
  expect(JSON.parse(readFileSync(saved, 'utf8')).fit.proportions).toEqual(expect.objectContaining({ [(await slider.getAttribute('data-ui'))!.replace('fit.slider.', '')]: -0.6 }));
  await app.press('fit.go.project.open');
  await app.press('project.open.new');
  await expect(slider).toHaveValue('0');
  await app.press('fit.go.project.open');
  await app.ui('project.open.file').setInputFiles(saved);
  await expect(app.ui('project.open.root')).toHaveCount(0);
  await expect(slider).toHaveValue('-0.6');

  // A file that is not a project changes nothing and says so.
  await app.press('fit.go.project.open');
  await app.ui('project.open.file').setInputFiles({ name: 'notes.json', mimeType: 'application/json', buffer: Buffer.from('{"hello": 1}') });
  await expect(app.ui('project.open.error')).toBeVisible();
  await app.press('project.open.close');
  await expect(slider).toHaveValue('-0.6');
});
