/**
 * Accessibility (SPEC 17.8): an axe scan of every pane finds no serious or critical violation (WCAG 2.2 A and AA).
 */
import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';
import { open } from './support';

const PANES = ['', 'claims', 'claims/KS-26-104234', 'claims/batch', 'claims/answers', 'activity', 'how', 'how/joins', 'how/data/claims'];

for (const route of PANES) {
  test(`no serious accessibility problem on #/${route}`, async ({ page }) => {
    await open(page, route);
    const result = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
    const serious = result.violations.filter((v) => v.impact === 'serious' || v.impact === 'critical');
    expect(serious.map((v) => `${v.id}: ${v.help} (${v.nodes.length}) ${v.nodes.slice(0, 3).map((n) => n.target.join(' ')).join(' | ')}`)).toEqual([]);
  });
}
