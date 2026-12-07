/**
 * End-to-end tests (SPEC 18) at 1440 × 900, against the built app (`npm run build`, then `vite preview`): the panes,
 * the flows of the morning, and an accessibility scan. Chrome comes from Playwright, or from CHROME_PATH.
 */
import { defineConfig } from '@playwright/test';

// The port of `vite preview`; a preview that is already running (locally) is reused. The site is served under the
// base path it was built with (BASE_PATH, "/<repo>/" in CI).
const port = 4173;
const base = process.env.BASE_PATH ?? '/';

export default defineConfig({
  testDir: 'e2e',
  timeout: 90_000,
  expect: { timeout: 15_000 },
  // Every test opens its own browser context (its own OPFS workspace), so tests run side by side: 3 workers on the
  // 4-core CI runner, 2 locally. This took the end-to-end step from about 80 to about 30 seconds.
  fullyParallel: true,
  workers: process.env.CI ? 3 : 2,
  reporter: [['list']],
  outputDir: 'test-results/e2e',
  use: {
    baseURL: `http://localhost:${port}${base}`,
    viewport: { width: 1440, height: 900 },
    launchOptions: { executablePath: process.env.CHROME_PATH || undefined },
    acceptDownloads: true,
  },
  webServer: {
    command: `npm run preview -- --port ${port} --strictPort`,
    url: `http://localhost:${port}${base}`,
    reuseExistingServer: !process.env.CI,
    timeout: 60_000,
  },
});
