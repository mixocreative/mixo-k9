// The stage walk (spec §11, §04A): enters every shipped stage by every way in and leaves by every way out,
// pressing each key with a real pointer, and counts its checks against tests/stage-walk.count.json.
//
// What is checked at each key: it is on screen; its word has 4.5:1 and its icon 3:1 against the fill drawn under
// the pointer; under a coarse pointer it is at least 44 px each way; pressing it writes the expected move-log
// line, shows the target's root, leaves exactly one primary where the view has one, and no data-ui name is on
// screen twice.
// Two moves have no key: the export job makes them itself when its worker ends (done, or failed). The walk
// starts a real export and waits for each: a default dog for done, a size of zero for failed.
// Trap: the count is the guard. A loop that silently runs fewer times still passes every check it makes; the
// fixed total is what fails. Lower it only with the stage or key that was removed, in the same commit.
import { readFileSync } from 'node:fs';
import { expect, test, type Locator } from '@playwright/test';
import { formatMove } from './format-move';
import { closeHandle, decidePrimary, keysForMove, primaryHandle, rootHandle } from '../../src/stages/handles';
import { entryOf, isOpen, MOVES, STAGE_IDS, type Gate, type Move, type StageId } from '../../src/stages/registry';

// A production build, and no breed has a procedural coat: both gates are closed, so `coat` and `dev.assetPreview`
// do not exist and are skipped ("capability-gated stages are skipped", spec §11).
const OPEN_GATES: readonly Gate[] = [];
const shipped = (id: StageId) => isOpen(id, OPEN_GATES);
const SHIPPED_MOVES = MOVES.filter((move) => shipped(move.from) && shipped(move.to));
const isDialog = (id: StageId) => entryOf(id).kind === 'dialog';
const EXPECTED: Record<string, number> = JSON.parse(readFileSync('tests/stage-walk.count.json', 'utf8'));
const MIN_TOUCH_PX = 44;

/** WCAG contrast of a key's word and icon against the fill actually drawn under them. Runs in the page. */
function measureContrast(key: Element): { text: number; icon: number } {
  // Computed colours come as rgb()/rgba(), or as color(srgb r g b / a) once color-mix() is involved.
  const parse = (css: string): number[] => {
    const numbers = (css.match(/-?[\d.]+(?:e-?\d+)?%?/g) ?? []).map((n) => (n.endsWith('%') ? parseFloat(n) / 100 : parseFloat(n)));
    const [r, g, b, a = 1] = numbers;
    return css.startsWith('color(') ? [r, g, b, a] : [r / 255, g / 255, b / 255, a];
  };
  const over = (top: number[], under: number[]) => top.slice(0, 3).map((c, i) => c * top[3] + under[i] * (1 - top[3]));
  // The fill: every background from the key up to the first opaque one, composited over white.
  const layers: number[][] = [];
  for (let node: Element | null = key; node; node = node.parentElement) {
    const fill = parse(getComputedStyle(node).backgroundColor);
    if (fill[3] > 0) layers.push(fill);
    if (fill[3] === 1) break;
  }
  const fill = layers.reduceRight((under, layer) => over(layer, under), [1, 1, 1]);
  const luminance = (rgb: number[]) => {
    const [r, g, b] = rgb.map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const ratio = (css: string) => {
    const [light, dark] = [luminance(over(parse(css), fill)), luminance(fill)].sort((a, b) => b - a);
    return (light + 0.05) / (dark + 0.05);
  };
  const icon = key.querySelector('svg');
  return { text: ratio(getComputedStyle(key).color), icon: icon ? ratio(getComputedStyle(icon).color) : Infinity };
}

test('the stage walk visits every shipped stage by every key', async ({ page }, testInfo) => {
  const touch = testInfo.project.use.hasTouch === true;
  let checks = 0;
  /** One counted check. Every assertion of the walk goes through here, so the total means something. */
  const check = async (what: string, assertion: () => Promise<void> | void) => {
    await test.step(what, assertion, { box: true });
    checks += 1;
  };

  const log: string[] = [];
  page.on('console', (message) => { if (message.text().startsWith('[stage]')) log.push(message.text()); });
  const pageErrors: string[] = [];
  page.on('pageerror', (error) => pageErrors.push(error.message));

  const ui = (handle: string): Locator => page.locator(`[data-ui="${handle}"]`);
  // Where the app is, as the walk believes it; every press checks the belief against the screen and the log.
  let stage: StageId = 'boot';
  let dialog: StageId | null = null;
  const visited = new Set<StageId>(['boot']);

  // The export job fetches the detail mesh first, and the walk holds that request: a running export then stays
  // running until the walk wants it to end, so Cancel is always there to press. Without the hold the export
  // can finish while the walk is still measuring the Cancel key, and the app is one stage ahead of the walk.
  let releaseDetail = () => {};
  let detailGate = Promise.resolve();
  const holdDetail = () => { detailGate = new Promise((resolve) => { releaseDetail = resolve; }); };
  await page.route('**/detail.glb', async (route) => { await detailGate; await route.continue(); });
  holdDetail();

  /** Presses one key that performs `move`, or lets the export run and waits for the move the job makes itself, and checks everything listed in the header. */
  const press = async (move: Move, handle: string | undefined) => {
    if (handle) await pressKey(handle);
    else releaseDetail();
    await afterMove(move, handle ? undefined : { timeout: 120_000 });
    if (!handle) holdDetail();
  };

  const pressKey = async (handle: string) => {
    const key = ui(handle);
    await check(`${handle} is on screen`, () => expect(key).toBeVisible());
    if (!touch) await key.hover();
    const contrast = await key.evaluate(measureContrast);
    await check(`${handle} word contrast ${contrast.text.toFixed(2)}`, () => expect(contrast.text).toBeGreaterThanOrEqual(4.5));
    await check(`${handle} icon contrast ${contrast.icon.toFixed(2)}`, () => expect(contrast.icon).toBeGreaterThanOrEqual(3));
    if (await page.evaluate(() => matchMedia('(pointer: coarse)').matches)) {
      const box = (await key.boundingBox())!;
      await check(`${handle} is a ${MIN_TOUCH_PX}px touch target`, () => expect(Math.min(box.width, box.height)).toBeGreaterThanOrEqual(MIN_TOUCH_PX));
    }
    await (touch ? key.tap() : key.click());
  };

  const afterMove = async (move: Move, wait?: { timeout: number }) => {
    if (isDialog(move.to)) dialog = move.to; else { stage = move.to; dialog = null; }
    visited.add(move.to);
    const line = formatMove(move);
    await check(`log: ${line}`, () => expect.poll(() => log.at(-1), wait).toBe(line));
    await check(`${move.to} root is shown`, () => expect(ui(rootHandle(move.to))).toBeVisible());
    const primary = decidePrimary(stage);
    await check(`${stage} shows ${primary ? 'one primary' : 'no primary'}`, async () => {
      await expect(page.locator('.primary:visible')).toHaveCount(primary ? 1 : 0);
      if (primary) await expect(ui(primaryHandle(stage))).toBeVisible();
    });
    await check('no data-ui name is on screen twice', async () => {
      const names = await page.locator('[data-ui]').evaluateAll((nodes) => nodes.map((node) => node.getAttribute('data-ui')));
      expect(names.filter((name, i) => names.indexOf(name) !== i)).toEqual([]);
    });
  };

  /** Gets to a stage (never a dialog) by the shortest run of allowed moves, pressing real keys on the way. */
  const reach = async (target: StageId) => {
    if (dialog) await press({ from: dialog, to: stage, reason: 'user' }, closeHandle(dialog));
    const cameBy = new Map<StageId, Move | null>([[stage, null]]);
    const queue: StageId[] = [stage];
    while (queue.length && !cameBy.has(target)) {
      const at = queue.shift()!;
      for (const move of SHIPPED_MOVES) {
        if (move.from !== at || isDialog(move.to) || cameBy.has(move.to)) continue;
        cameBy.set(move.to, move);
        queue.push(move.to);
      }
    }
    const path: Move[] = [];
    for (let move = cameBy.get(target); move; move = cameBy.get(move.from)) path.unshift(move);
    expect(cameBy.has(target), `${target} can be reached from ${stage}`).toBe(true);
    for (const move of path) await press(move, keysForMove(move)[0]);
  };

  await page.goto('./');
  // boot has no key: it moves on by itself, and the log says so.
  await check('boot moves on to breed', () => expect.poll(() => log[0]).toBe(formatMove({ from: 'boot', to: 'breed', reason: 'restore' })));
  stage = 'breed';
  visited.add('breed');
  await check('breed root is shown', () => expect(ui(rootHandle('breed'))).toBeVisible());
  // The dog loads behind the first stage. An export started before it is there has nothing to export.
  await check('the dog is on show', () => expect(ui('viewport.canvas')).toHaveAttribute('data-state', 'dog', { timeout: 60_000 }));
  // The walk is about the stages, and exports some fifteen times: it takes the Labrador, whose standing export
  // is under a second. The first breed of the list is whichever sorts first; on 2026-12-14 that was a draft
  // whose standing dog is rebuilt (16 s an export), which ran the walk past its timeout. Each breed's own
  // export is checked in tests/unit/breed-evaluation.test.ts. Not a counted check: it is setup, not a move.
  const labrador = ui('breed.choice.labrador-placeholder');
  if ((await labrador.getAttribute('aria-pressed')) !== 'true') {
    await (touch ? labrador.tap() : labrador.click());
    await expect(labrador).toHaveAttribute('aria-pressed', 'true', { timeout: 60_000 });
  }

  for (const move of SHIPPED_MOVES) {
    if (move.from !== 'boot' && keysForMove(move).length === 0) {
      // The export job's own moves. A size of zero cannot be made, so that export fails whatever the dog is.
      const size = ui('export.setup.size');
      await reach('export.setup');
      if (move.reason === 'exportFailed') await size.fill('0');
      await reach(move.from);
      await press(move, undefined);
      if (move.reason === 'exportFailed') {
        await reach('export.setup');
        await size.fill('80');
      }
      continue;
    }
    for (const handle of keysForMove(move)) {
      if (isDialog(move.from)) {
        // A dialog is left back to the stage it is over: get there, open it, then press Close.
        const open: Move = { from: move.to, to: move.from, reason: 'user' };
        if (dialog !== move.from || stage !== move.to) {
          await reach(move.to);
          await press(open, keysForMove(open)[0]);
        }
      } else if (dialog || stage !== move.from) {
        await reach(move.from);
      }
      await press(move, handle);
    }
  }

  // Esc is the other way out of a dialog; it must go through goTo like Close does.
  for (const id of STAGE_IDS.filter((stageId) => isDialog(stageId) && shipped(stageId))) {
    await reach('breed');
    const open: Move = { from: 'breed', to: id, reason: 'user' };
    await press(open, keysForMove(open)[0]);
    await page.keyboard.press('Escape');
    dialog = null;
    await check(`Esc closes ${id}`, async () => {
      await expect.poll(() => log.at(-1)).toBe(formatMove({ from: id, to: 'breed', reason: 'user' }));
      await expect(ui(rootHandle(id))).toHaveCount(0);
    });
  }

  await check('every shipped stage was visited', () => expect([...visited].sort()).toEqual(STAGE_IDS.filter(shipped).sort()));
  // Trap this check exists for: a broken wordmark.svg leaves an empty header and nothing else notices.
  await check('the wordmark loads as an image', async () => {
    const width = await page.evaluate(async () => {
      const image = new Image();
      image.src = new URL('wordmark.svg', document.baseURI).href;
      await image.decode();
      return image.naturalWidth;
    });
    expect(width).toBeGreaterThan(0);
    await expect(ui('shell.wordmark')).toBeVisible();
  });
  await check('?where=1 shows the stage id', async () => {
    await page.goto('./?where=1');
    await expect(ui('where.stage')).toBeVisible();
    await expect(ui('where.stage')).toHaveText('breed');
  });
  await check('no page error', () => expect(pageErrors).toEqual([]));

  const expected = EXPECTED[testInfo.project.name];
  expect(checks, `the walk made ${checks} checks; tests/stage-walk.count.json expects ${expected} for ${testInfo.project.name}. `
    + 'Fewer means a check stopped running. If stages or keys changed on purpose, update the file in the same commit.').toBe(expected);
});
