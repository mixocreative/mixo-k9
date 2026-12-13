// The WebGL probe (BUILD-PLAN Gate 0 task 9): a Babylon engine renders one frame in this browser, on this
// machine. Where it runs headless with software GL (a CI runner), a pass here is what lets the stage walk and
// T07 run in CI; a failure means START-HERE's local checks are required before every push.
// The result is printed and attached to the report; calibration/gate-0-report.md records it per machine.
import { expect, test } from '@playwright/test';

test('a Babylon engine renders one frame', async ({ page }, testInfo) => {
  await page.goto('./?probe=webgl');
  const report = page.locator('[data-ui="probe.webgl"]');
  await expect(report).toContainText('"ok"');
  const text = (await report.textContent())!;
  console.log(`webgl probe ${testInfo.project.name}: ${text.replace(/\s+/g, ' ')}`);
  await testInfo.attach('webgl-probe.json', { body: text, contentType: 'application/json' });
  const result = JSON.parse(text);
  expect(result, text).toMatchObject({ ok: true, webglVersion: 2, frames: 1 });
});
