/** Helpers for the end-to-end tests: open a pane and wait for it, and collect console errors. */
import { expect, type Page } from '@playwright/test';

/** Open a route and wait until the pane has rendered (the shell's main landmark and the data are there). */
export async function open(page: Page, route: string): Promise<void> {
  await page.goto(`#/${route}`);
  await expect(page.locator('main')).toBeVisible();
  await page.waitForLoadState('networkidle');
}

/** Errors the page logs; a test asserts there are none. */
export function consoleErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
  page.on('pageerror', (e) => errors.push(e.message));
  return errors;
}

/** The hero number on the Overview: "58 of 189" -> [58, 189]. */
export async function heroNumber(page: Page): Promise<[number, number]> {
  const text = (await page.locator('[aria-labelledby="hero-label"] p').first().innerText()).replace(/\s+/g, ' ');
  const m = /(\d+)\s*of\s*(\d+)/.exec(text);
  if (!m) throw new Error(`No hero number in "${text}"`);
  return [Number(m[1]), Number(m[2])];
}

/** "Done today" on the Overview: "58 of 249" -> [58, 249]. */
export async function doneToday(page: Page): Promise<[number, number]> {
  const tile = page.getByRole('link', { name: /Done today/ });
  const m = /(\d+)\s*of\s*(\d+)/.exec((await tile.innerText()).replace(/\s+/g, ' '));
  if (!m) throw new Error('No "Done today" tile');
  return [Number(m[1]), Number(m[2])];
}
