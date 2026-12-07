/**
 * Batch approval (SPEC 12.1, decision D7): the standard replies of the batch lane, approved with one click.
 *
 * Which replies the batch sends is decided here from the pipeline's lane and the state of each case now: a reply
 * goes in while its case is open, its reply is ready, and Lena hasn't taken it out to read it on its own. What
 * every one of them has in common comes from the pipeline (summary.batch); this module only counts and samples.
 */
import type { ReplyChannel, WorkItem } from './types';
import type { RowStatus } from './caseState';

/** What batch approval needs to know about a case now. */
export interface BatchRow {
  it: WorkItem;
  status: RowStatus;
  done: boolean;
  /** Lena took the reply out of the batch. */
  excluded: boolean;
}

export interface BatchSplit<R extends BatchRow> {
  /** The replies the batch would send now. */
  included: R[];
  /** Taken out by Lena: they wait in their step as "Needs you". */
  excluded: R[];
  /** Still open, but their reply isn't ready any more (Lena's text has a warning, say): they need her first. */
  needYou: R[];
  /** Sent or otherwise done. */
  done: R[];
}

/** The batch lane's cases, split by what the batch does with each. */
export function splitBatch<R extends BatchRow>(rows: Iterable<R>): BatchSplit<R> {
  const out: BatchSplit<R> = { included: [], excluded: [], needYou: [], done: [] };
  for (const r of rows) {
    if (r.it.lane !== 'batch') continue;
    if (r.done) out.done.push(r);
    else if (r.excluded) out.excluded.push(r);
    else if (r.status === 'ready') out.included.push(r);
    else out.needYou.push(r);
  }
  return out;
}

/** A reply Lena took out of the batch waits in its step for her to read it: "Needs you" instead of "Ready" (12.1). */
export const statusOutOfBatch = (status: RowStatus, excluded: boolean): RowStatus =>
  excluded && status === 'ready' ? 'needs_you' : status;

/** True if a row can be ticked in batch approval: an open batch case whose reply is ready, or one taken out. */
export const batchSelectable = (r: BatchRow): boolean => r.it.lane === 'batch' && !r.done && (r.status === 'ready' || r.excluded);

/** Replies per channel, most first ("app 31, email 16, WhatsApp 4, SMS 7"). */
export function perChannel(rows: BatchRow[]): [ReplyChannel, number][] {
  const counts = new Map<ReplyChannel, number>();
  for (const r of rows) counts.set(r.it.reply_channel, (counts.get(r.it.reply_channel) ?? 0) + 1);
  return [...counts].sort((a, b) => b[1] - a[1]);
}

/** A small seeded random generator (mulberry32): the same seed draws the same sample. */
function random(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** `n` items drawn at random without repeats; "Show 5 others" asks again with another seed. */
export function sample<T>(items: readonly T[], n: number, seed: number): T[] {
  const next = random(seed);
  const pool = [...items];
  for (let i = pool.length - 1; i > 0; i--) {
    const j = Math.floor(next() * (i + 1));
    [pool[i], pool[j]] = [pool[j]!, pool[i]!];
  }
  return pool.slice(0, n);
}
