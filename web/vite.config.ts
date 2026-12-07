/**
 * Vite configuration of the Kumulus web app (SPEC 6.1, 6.3, appendix B2).
 *
 * - `base` comes from BASE_PATH, so GitHub Pages can serve the site under "/<repo>/" and a renamed repository
 *   doesn't break it. Data files are fetched relative to `import.meta.env.BASE_URL`.
 * - The SQLite WASM package is excluded from dependency pre-bundling: it finds its .wasm file next to itself.
 * - The database worker is an ES module worker.
 * - `server.fs.allow` includes the repository root, because the app imports the workspace schema
 *   (`prep/kumulus_prep/workspace/schema.sql`), the one file both the pipeline and the app use.
 * - No COOP/COEP headers: the `opfs-sahpool` storage needs none, and GitHub Pages can't send them.
 * - The libraries go into chunks of their own (React, the charts, the UI primitives), so the app's own code is
 *   small and a new version of the app reuses the cached libraries. The panes other than the Overview load when
 *   opened (React.lazy in App.tsx).
 */
/// <reference types="vitest/config" />
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const repoRoot = fileURLToPath(new URL('..', import.meta.url));

/** ECharts modules only How it works uses (the Sankey of chart c, legends): kept out of the shared chart chunk. */
const HOW_ONLY = /echarts[\\/]lib[\\/](chart[\\/]sankey|component[\\/]legend)/;

export default defineConfig({
  base: process.env.BASE_PATH ?? '/',
  plugins: [react()],
  optimizeDeps: { exclude: ['@sqlite.org/sqlite-wasm'] },
  worker: { format: 'es' },
  server: { fs: { allow: [repoRoot] } },
  build: {
    target: 'es2022',
    sourcemap: true,
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            { name: 'react', test: /node_modules[\\/](react|react-dom|scheduler|react-router)[\\/]/ },
            // ECharts and its renderer, except the parts only How it works uses (they load with that pane).
            { name: 'echarts', test: (id) => /node_modules[\\/](echarts|tslib)[\\/]/.test(id) && !HOW_ONLY.test(id) },
            // Captured first, so ECharts' group doesn't take its renderer in as a dependency.
            { name: 'zrender', test: /node_modules[\\/]zrender[\\/]/, priority: 1 },
            { name: 'ui', test: /node_modules[\\/](radix-ui|@radix-ui|lucide-react|zustand|@floating-ui)[\\/]/ },
          ],
        },
      },
    },
  },
  test: {
    environment: 'node', // component tests opt in with // @vitest-environment jsdom
    include: ['tests/**/*.test.ts', 'tests/**/*.test.tsx'],
  },
});
