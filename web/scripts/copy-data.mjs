// `npm run data`: build the app's data with the pipeline and copy it into public/data/ (git-ignored).
//
// Runs `python -m kumulus_prep` on the claims export, appending every .xlsx in data/extra/ in name order (the same
// as CI), then copies kumulus_data.json and kumulus.db. With --copy-only it copies what prep/output already holds.
// PYTHON picks the interpreter (default: python3, then python).
import { execFileSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const web = dirname(dirname(fileURLToPath(import.meta.url)));
const repo = dirname(web);
const prep = join(repo, 'prep');
const output = join(prep, 'output');
const target = join(web, 'public', 'data');
const FILES = ['kumulus_data.json', 'kumulus.db'];

/** The first Python interpreter that runs. */
function python() {
  for (const candidate of [process.env.PYTHON, 'python3', 'python'].filter(Boolean)) {
    try {
      execFileSync(candidate, ['--version'], { stdio: 'ignore' });
      return candidate;
    } catch {
      // try the next one
    }
  }
  throw new Error('No Python found. Set PYTHON to the interpreter that has prep/requirements.txt installed.');
}

/** Run the pipeline on the export plus every extra file, as CI does. */
function runPipeline() {
  const extraDir = join(repo, 'data', 'extra');
  const extra = existsSync(extraDir)
    ? readdirSync(extraDir).filter((f) => f.endsWith('.xlsx')).sort().flatMap((f) => ['--append', join(extraDir, f)])
    : [];
  const args = ['-m', 'kumulus_prep', '--input', join(repo, 'data', 'Kumulus - Claims Export 14 July 2026.xlsx'),
    ...extra, '--out', 'output'];
  execFileSync(python(), args, { cwd: prep, stdio: 'inherit' });
}

if (!process.argv.includes('--copy-only')) runPipeline();
mkdirSync(target, { recursive: true });
for (const f of FILES) {
  if (!existsSync(join(output, f))) throw new Error(`${f} is missing in prep/output. Run npm run data without --copy-only.`);
  copyFileSync(join(output, f), join(target, f));
  console.log(`copied ${f} -> public/data/`);
}
