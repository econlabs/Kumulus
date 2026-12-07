// Screenshots of the app at 1440 × 900 (SPEC 18): `node scripts/screenshot.mjs <url> <out.png> [route ...]`.
// Uses Playwright's Chromium, or the browser named in CHROME_PATH. Run against `npm run preview` or `npm run dev`.
import { chromium } from '@playwright/test';

const [base = 'http://localhost:4173/', out = 'screenshot.png', ...routes] = process.argv.slice(2);
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const errors = [];
page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
page.on('pageerror', (e) => errors.push(e.message));
for (const [i, route] of (routes.length ? routes : ['']).entries()) {
  await page.goto(`${base}#/${route}`, { waitUntil: 'networkidle' });
  await page.waitForSelector('main', { timeout: 20000 });
  await page.waitForTimeout(800);
  const file = routes.length > 1 ? out.replace(/\.png$/, `-${i + 1}.png`) : out;
  await page.screenshot({ path: file, fullPage: false });
  const scroll = await page.evaluate(() => globalThis.document.documentElement.scrollHeight);
  console.log(`${file}: page height ${scroll}px`);
}
if (errors.length) console.log('console errors:\n' + errors.join('\n'));
await browser.close();
