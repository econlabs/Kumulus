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
 */
/// <reference types="vitest/config" />
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const repoRoot = fileURLToPath(new URL('..', import.meta.url));

export default defineConfig({
  base: process.env.BASE_PATH ?? '/',
  plugins: [react()],
  optimizeDeps: { exclude: ['@sqlite.org/sqlite-wasm'] },
  worker: { format: 'es' },
  server: { fs: { allow: [repoRoot] } },
  build: { target: 'es2022', sourcemap: true },
  test: {
    environment: 'node', // component tests opt in with // @vitest-environment jsdom
    include: ['tests/**/*.test.ts', 'tests/**/*.test.tsx'],
  },
});
