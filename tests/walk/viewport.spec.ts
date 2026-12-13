// The 3D viewport in a real browser (src/render/): the first breed of breeds.json loads and is drawn, a key floating over the
// view still takes its press, and a browser without WebGL gets words, never a blank view.
// The stage walk covers the view with no dog; this file covers what the walk cannot see.
import { expect, test } from '@playwright/test';
import { rootHandle, stepHandle } from '../../src/stages/handles';

const canvas = '[data-ui="viewport.canvas"]';

test('the breed loads and is drawn', async ({ page }) => {
  const pageErrors: string[] = [];
  page.on('pageerror', (error) => pageErrors.push(error.message));
  await page.goto('./');
  await expect(page.locator(canvas)).toHaveAttribute('data-state', 'dog', { timeout: 60_000 });
  await expect(page.locator('.viewport-note')).toHaveCount(0);

  // Drawn means some pixel of the canvas is not the transparent clear colour. Read from a copy: the WebGL
  // buffer itself is cleared after each frame is shown. The scene draws on demand, so a still dog has an
  // empty buffer: the drag event asks for a frame, and the copy is taken in that same frame.
  const drawn = () => page.locator(canvas).evaluate((node) => {
    const source = node as HTMLCanvasElement;
    const copy = document.createElement('canvas');
    copy.width = 64;
    copy.height = 64;
    const context = copy.getContext('2d')!;
    source.dispatchEvent(new PointerEvent('pointermove', { buttons: 1 }));
    return new Promise<boolean>((resolve) => requestAnimationFrame(() => {
      context.drawImage(source, 0, 0, 64, 64);
      resolve(context.getImageData(0, 0, 64, 64).data.some((value, i) => i % 4 === 3 && value > 0));
    }));
  });
  await expect.poll(drawn).toBe(true);

  // The canvas fills the view, and a key over it is still the thing under the pointer.
  const [view, drawing] = [await page.locator('main.viewport').boundingBox(), await page.locator(canvas).boundingBox()];
  expect(drawing).toEqual(view);
  await page.locator(`[data-ui="${stepHandle('fit')}"]`).click();
  await expect(page.locator('main.viewport')).toHaveAttribute('data-ui', rootHandle('fit'));
  // The same scene after a move: still the dog, not a reload.
  await expect(page.locator(canvas)).toHaveAttribute('data-state', 'dog');
  expect(pageErrors).toEqual([]);
});

test('without WebGL the view says so', async ({ page }) => {
  // A browser with WebGL switched off answers null for the context; nothing else about the page changes.
  await page.addInitScript(() => {
    const getContext = HTMLCanvasElement.prototype.getContext;
    Object.defineProperty(HTMLCanvasElement.prototype, 'getContext', {
      value(this: HTMLCanvasElement, kind: string, options?: unknown) {
        return kind.includes('webgl') ? null : Reflect.apply(getContext, this, [kind, options]);
      },
    });
  });
  await page.goto('./');
  // The scene's chunk is over a megabyte and four browsers load it at once: give it the time the dog gets.
  await expect(page.locator(canvas)).toHaveAttribute('data-state', 'noWebgl', { timeout: 60_000 });
  await expect(page.locator('.viewport-note')).toContainText('WebGL');
});
