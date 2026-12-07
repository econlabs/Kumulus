/**
 * The flows of the morning (SPEC 18): approve the batch and watch the one number; reload and keep the work (OPFS);
 * a hold that ends returns its case; download the work and load it in another browser; a second tab is read-only;
 * the line between list and case can be dragged, and the width stays after a reload.
 * Every test starts in a fresh browser context, so with an empty workspace.
 */
import { expect, test } from '@playwright/test';
import { consoleErrors, doneToday, heroNumber, open } from './support';

test('approving the batch counts in the one number and in done today, and survives a reload', async ({ page }) => {
  const errors = consoleErrors(page);
  await open(page, '');
  const [inTime, total] = await heroNumber(page);
  expect(inTime).toBe(0);
  await open(page, 'claims/batch');
  const send = page.getByRole('button', { name: /^Send \d+ replies \(simulated\)$/ });
  const n = Number(/Send (\d+)/.exec(await send.innerText())![1]);
  await send.click();
  await expect(page.getByText(`Sent ${n} replies (simulated)`).first()).toBeVisible();
  await open(page, '');
  expect(await heroNumber(page)).toEqual([n, total]);
  expect((await doneToday(page))[0]).toBe(n);
  // The work is kept in the browser's private storage (OPFS): a reload brings it back.
  await page.reload();
  await expect(page.locator('main')).toBeVisible();
  await expect.poll(() => heroNumber(page)).toEqual([n, total]);
  expect(errors).toEqual([]);
});

test('a case on hold returns to its step when the clock passes the date', async ({ page }) => {
  await open(page, 'claims/KS-26-110327');
  await page.getByRole('button', { name: 'Put on hold' }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Comes back on').fill('2026-07-14T10:00');
  await dialog.getByLabel('Reason').fill('Customer calls back at ten');
  await dialog.getByRole('button', { name: /^Put on hold$/ }).click();
  await open(page, 'claims');
  await expect(page.getByRole('rowgroup', { name: 'On hold' })).toBeVisible();
  // Move the clock to 10:05: the hold is over and the case is back in its step.
  await page.getByRole('button', { name: /Simulated time/ }).click();
  const slider = page.getByRole('slider');
  await slider.focus();
  for (let i = 0; i < 28; i++) await page.keyboard.press('ArrowRight');
  await page.keyboard.press('Escape');
  await expect(page.getByRole('rowgroup', { name: 'On hold' })).toHaveCount(0);
});

test('the work downloaded as workspace.db opens in another browser with Load my work', async ({ page, browser }) => {
  await open(page, 'claims/batch');
  await page.getByRole('button', { name: /^Send \d+ replies \(simulated\)$/ }).click();
  await expect(page.getByText(/^Sent \d+ replies \(simulated\)$/).first()).toBeVisible();
  await page.getByRole('button', { name: 'My work' }).click();
  const [download] = await Promise.all([page.waitForEvent('download'), page.getByRole('menuitem', { name: /Download my work/ }).click()]);
  const file = await download.path();
  // A second browser starts empty, loads the file, and shows the same work.
  const other = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page2 = await other.newPage();
  await open(page2, '');
  expect((await heroNumber(page2))[0]).toBe(0);
  await page2.getByRole('button', { name: 'My work' }).click();
  const [chooser] = await Promise.all([page2.waitForEvent('filechooser'), page2.getByRole('menuitem', { name: /Load my work/ }).click()]);
  await chooser.setFiles(file!);
  await expect.poll(async () => (await heroNumber(page2))[0]).toBeGreaterThan(0);
  await other.close();
});

test('a second tab opens read-only', async ({ page, context }) => {
  await open(page, '');
  const second = await context.newPage();
  await open(second, '');
  await expect(second.getByText(/Open in another tab/)).toBeVisible();
  await second.close();
});

test('the line between list and case can be dragged, moved with the keyboard and keeps its place', async ({ page }) => {
  const errors = consoleErrors(page);
  await open(page, 'claims/KS-26-110327');
  const list = page.locator('#claims-list');
  const handle = page.getByRole('separator', { name: 'Width of the list' });
  const before = (await list.boundingBox())!.width;
  // Drag the line 300 px to the right: the list gets that much wider.
  const box = (await handle.boundingBox())!;
  const y = box.y + box.height / 2;
  await page.mouse.move(box.x + box.width / 2, y);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2 + 300, y, { steps: 6 });
  await page.mouse.up();
  const dragged = (await list.boundingBox())!.width;
  expect(dragged).toBeGreaterThan(before + 250);
  // The width is a preference: it stays after a reload.
  await page.reload();
  await expect(handle).toBeVisible();
  await expect.poll(async () => Math.round((await list.boundingBox())!.width)).toBe(Math.round(dragged));
  // The keyboard moves it too: Home goes to the narrowest list, a double-click back to the start (40 %).
  await handle.focus();
  await page.keyboard.press('Home');
  await expect(handle).toHaveAttribute('aria-valuenow', '30');
  await handle.dblclick();
  await expect(handle).toHaveAttribute('aria-valuenow', '40');
  expect(errors).toEqual([]);
});

test('three tabs; Due sorts by deadline; the Overview opens the cases at the storm place', async ({ page }) => {
  const errors = consoleErrors(page);
  await open(page, 'claims');
  const tabs = page.getByRole('tablist', { name: 'Group by' }).getByRole('tab');
  await expect(tabs).toHaveText(['Work plan', 'Due', 'Questions']);
  // The column names stand once above the groups and stay in view while the list scrolls.
  const header = page.getByRole('columnheader', { name: 'Why here' });
  await expect(header).toBeVisible();
  await page.locator('#claims-list > div').last().evaluate((el) => el.scrollBy(0, 3000));
  await expect(header).toBeInViewport();
  // Due: the list is by deadline, so the most overdue case leads the overdue group, and the sort menu gives way.
  await tabs.filter({ hasText: 'Due' }).click();
  await expect(page.getByText('Sorted by due time')).toBeVisible();
  const overdue = page.getByRole('rowgroup', { name: 'Overdue' });
  await expect(overdue.getByRole('row').nth(1)).toContainText('Andrea Eder');
  await expect(overdue.getByRole('row').nth(1)).toContainText('Step 3');
  // Questions: only cases with an open question, so no "No open question" group.
  await tabs.filter({ hasText: 'Questions' }).click();
  await expect(page.getByRole('rowgroup', { name: 'Please call me' })).toBeVisible();
  await expect(page.getByRole('rowgroup', { name: 'No open question' })).toHaveCount(0);
  await tabs.filter({ hasText: 'Work plan' }).click();
  // The Overview names the place with many storm cars and opens exactly its cases.
  await open(page, '');
  await page.getByRole('link', { name: 'Show the 31 cases' }).click();
  await expect(page.getByText('31 of 249 work items')).toBeVisible();
  expect(errors).toEqual([]);
});
