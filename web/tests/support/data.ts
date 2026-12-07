/**
 * Test data: the pipeline's kumulus_data.json, from public/data/ (npm run data, or CI's artifact) or else straight
 * from prep/output/. The tests check the app's domain code against the real data, never against copied numbers.
 */
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import type { KumulusData } from '../../src/domain/types';
import { toMin, type Clock } from '../../src/domain/time';

const CANDIDATES = ['../../public/data/kumulus_data.json', '../../../prep/output/kumulus_data.json'].map((p) =>
  fileURLToPath(new URL(p, import.meta.url)),
);

let cached: KumulusData | null = null;

/** The pipeline output (read once per test file). */
export function loadData(): KumulusData {
  if (cached) return cached;
  const file = CANDIDATES.find((p) => existsSync(p));
  if (!file) throw new Error('No kumulus_data.json: run `npm run data` (or the pipeline) first.');
  cached = JSON.parse(readFileSync(file, 'utf8')) as KumulusData;
  return cached;
}

/** The simulated clock at a wall-clock time, with the due-now window from config.yaml. */
export function clockAt(ts: string, data: KumulusData = loadData()): Clock {
  return { now: toMin(ts), dueNowWindow: data.rules.thresholds.due_now_window_minutes };
}
