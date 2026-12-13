// Posing by hand end to end in a real browser (spec §04 "Posing by hand", DECISIONS D-POSE-1): the handles
// come up over the dog, a front paw is dragged up (give paw), the head is turned by its joint, Undo and Redo
// step through it, the pose survives a reload and is saved as "my pose", and the hand-posed dog exports a
// Printable STL. On the phone the drags are a real finger where the browser can make one (Chromium).
import { expect, test } from '@playwright/test';

type Point = [number, number];

test('a paw is given and the head turned by hand; the pose survives a reload and exports Printable', async ({ page, browserName }, testInfo) => {
  const touch = testInfo.project.use.hasTouch === true;
  const pageErrors: string[] = [];
  page.on('pageerror', (error) => pageErrors.push(error.message));
  const ui = (handle: string) => page.locator(`[data-ui="${handle}"]`);
  const press = (handle: string) => (touch ? ui(handle).tap() : ui(handle).click());
  const open = async () => {
    await page.goto('./');
    await expect(ui('viewport.canvas')).toHaveAttribute('data-state', 'dog', { timeout: 60_000 });
    // The Labrador, as the other walks: the list's first breed is whichever sorts first, and changes.
    const labrador = ui('breed.choice.labrador-placeholder');
    if ((await labrador.count()) > 0 && (await labrador.getAttribute('aria-pressed')) !== 'true') {
      await press('breed.choice.labrador-placeholder');
      await expect(labrador).toHaveAttribute('aria-pressed', 'true', { timeout: 60_000 });
    }
    await press('shell.steps.pose');
  };
  /**
   * Where a handle is on the page, read from the overlay that draws it. Waits for the handle to be drawn and
   * for the picture to stand still: a view key, a turn of the view and a dock that grows all move the dog
   * for a few frames, and a press aimed at a handle that is still moving lands beside it.
   */
  const handle = async (id: string): Promise<Point> => {
    // Two frames first. Trap: while the page is busy (the detail mesh arriving) no frame is drawn, and two
    // reads that agree only mean nothing was drawn between them: the view key just pressed has not shown yet.
    const read = async () => {
      await page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))));
      return JSON.parse((await ui('viewport.pose').getAttribute('data-handles'))!)[id] as Point | undefined;
    };
    let [last, now]: (Point | undefined)[] = [undefined, await read()];
    await expect.poll(async () => {
      [last, now] = [now, await read()];
      return now !== undefined && last?.[0] === now[0] && last[1] === now[1];
    }, { intervals: [60], timeout: 60_000 }).toBe(true);
    const box = (await ui('viewport.pose').boundingBox())!;
    return [box.x + now![0], box.y + now![1]];
  };
  // One finger on Chromium's phone (CDP makes real touch points); the mouse elsewhere. WebKit has no way to
  // script a touch drag, so its phone run drags with the mouse: the same pointer events, pointerType aside.
  const finger = touch && browserName === 'chromium' ? await page.context().newCDPSession(page) : null;
  const drag = async ([x, y]: Point, [dx, dy]: Point) => {
    const steps = 8;
    const at = (n: number) => ({ x: x + (dx * n) / steps, y: y + (dy * n) / steps });
    if (finger) {
      await finger.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [at(0)] });
      for (let n = 1; n <= steps; n++) await finger.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [at(n)] });
      await finger.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    } else {
      await page.mouse.move(x, y);
      await page.mouse.down();
      for (let n = 1; n <= steps; n++) await page.mouse.move(at(n).x, at(n).y);
      await page.mouse.up();
    }
  };

  await open();
  await press('pose.preset.stand');
  await expect(ui('pose.edited')).toHaveCount(0);

  // ---- Drag paws: the handles come up, and a front paw follows the pointer up ----
  await press('pose.go.pose.drag');
  await press('pose.drag.view.side');
  const paw = await handle('front.R');
  const span = Math.abs((await handle('pelvis'))[1] - paw[1]); // hip to floor on screen: the dog's own size
  await drag(paw, [0, -span * 0.4]);
  // Polled: the overlay redraws on the next frame, which a slow browser has not drawn yet.
  await expect.poll(async () => paw[1] - (await handle('front.R'))[1], { message: 'the paw went up with the pointer' }).toBeGreaterThan(span * 0.25);
  const lifted = await handle('front.R');
  await expect(ui('viewport.pose')).toHaveAttribute('data-missed', '0');
  /** How high the right front paw is held above the left one, in hip heights: the same in any framing. */
  const lift = async () => {
    const [left, right, hip] = [await handle('front.L'), await handle('front.R'), await handle('pelvis')];
    return (left[1] - right[1]) / (left[1] - hip[1]);
  };
  const liftLeft = await lift();
  // The other front paw stayed on the floor.
  expect(Math.abs((await handle('front.L'))[1] - paw[1])).toBeLessThan(span * 0.1);

  // Undo puts the paw down, Redo lifts it again: a drag is one step.
  await press('pose.drag.undo');
  await expect.poll(async () => Math.abs((await handle('front.R'))[1] - paw[1])).toBeLessThan(2);
  await press('pose.drag.redo');
  await expect.poll(async () => Math.abs((await handle('front.R'))[1] - lifted[1])).toBeLessThan(2);

  // A press beside every handle still turns the view: from the side the two front paws are one behind the
  // other, and turning the view pulls them apart on screen.
  const box = (await ui('viewport.pose').boundingBox())!;
  const apart = async () => Math.abs((await handle('front.R'))[0] - (await handle('front.L'))[0]);
  const fromSide = await apart();
  await drag([box.x + box.width - 80, box.y + 90], [60, 0]); // top right: no panel, no handle
  await expect.poll(apart, { message: 'the view turned' }).toBeGreaterThan(fromSide + 5);
  await press('pose.drag.view.side');
  await expect.poll(apart).toBeLessThan(fromSide + 1);

  // ---- Rotate joints: the sister mode keeps the pose; the head turns about its joint ----
  await press('pose.drag.go.pose.rotate');
  const head = await handle('head');
  // The muzzle's direction from the head joint, in degrees on screen: the same however the dog is framed
  // (on a phone the dock grows when a joint is selected, and the view is framed afresh above it).
  const muzzle = async () => {
    const [from, to] = [await handle('head'), await handle('jaw')];
    return (Math.atan2(to[1] - from[1], to[0] - from[0]) * 180) / Math.PI;
  };
  const muzzleBefore = await muzzle();
  await drag(head, [-10, -45]);
  await expect(ui('pose.rotate.selected')).toHaveText('Head');
  await expect.poll(async () => Math.abs((await muzzle()) - muzzleBefore), { message: 'the muzzle swung with the head' }).toBeGreaterThan(10);
  await page.screenshot({ path: testInfo.outputPath('posed-by-hand.png') });
  await press('pose.rotate.primary'); // Done

  // ---- the Pose step says so, keeps it as one of the project's own poses ----
  await expect(ui('pose.edited')).toBeVisible();
  await expect(ui('pose.preset.stand')).toHaveAttribute('aria-pressed', 'false');
  await press('pose.saveMine');
  await expect(ui('pose.mine.0')).toBeVisible();

  // ---- and after a reload the dog is still posed, the saved pose still listed ----
  await open();
  await expect(ui('pose.edited')).toBeVisible();
  await expect(ui('pose.mine.0')).toBeVisible();
  await press('pose.go.pose.drag');
  await press('pose.drag.view.side');
  // Measured against the dog itself (hip to floor), not the screen: a reload frames the dog afresh.
  await expect.poll(lift, { message: 'the paw is where it was left' }).toBeCloseTo(liftLeft, 1);
  await press('pose.drag.primary');

  // ---- the hand-posed dog is a Printable STL ----
  await press('shell.steps.export.setup');
  await press('export.setup.primary');
  await expect(ui('export.result.label')).toHaveAttribute('data-label', 'printable', { timeout: 200_000 });
  const [download] = await Promise.all([page.waitForEvent('download'), press('export.result.download')]);
  expect(download.suggestedFilename()).toMatch(/\.stl$/);
  expect(pageErrors).toEqual([]);
});
