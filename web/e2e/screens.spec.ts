/**
 * Every pane at 1440 × 900 (SPEC 18): it renders without console errors, and a screenshot is kept in
 * test-results/screens for the review.
 */
import { expect, test } from '@playwright/test';
import { consoleErrors, open } from './support';

const SCREENS: [string, string, RegExp][] = [
  ['', 'overview', /Storm customers with a rule-compliant first reply in time/],
  ['claims', 'claims-list', /Ready for batch approval/],
  ['claims/KS-26-104234', 'claims-case', /Reply to the customer/],
  ['claims/batch', 'claims-batch', /What every one of them has/],
  ['claims/answers?intent=can_drive', 'claims-answers', /Can I still drive it\?/],
  ['activity', 'activity', /Nothing recorded yet/],
  ['how', 'how-it-works', /The morning in numbers/],
  ['how/evidence', 'how-evidence', /Why the \d+ pending AI drafts are blocked/],
  ['how/joins', 'how-joins', /Policy links/],
  ['how/data/claims', 'how-raw-data', /rows/],
];

for (const [route, name, expected] of SCREENS) {
  test(`${name} renders at 1440 x 900`, async ({ page }) => {
    const errors = consoleErrors(page);
    await open(page, route);
    await expect(page.getByText(expected).first()).toBeVisible();
    await page.screenshot({ path: `test-results/screens/${name}.png` });
    expect(errors).toEqual([]);
  });
}
