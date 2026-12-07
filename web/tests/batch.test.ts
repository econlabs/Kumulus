/** Batch approval (SPEC 12.1, D7) on the real data: which replies the batch sends, per channel, and its samples. */
import { describe, expect, it } from 'vitest';
import { batchSelectable, perChannel, sample, splitBatch, statusOutOfBatch, type BatchRow } from '../src/domain/batch';
import { makeLiveCheck, rowStatus } from '../src/domain/reply';
import { EMPTY_WORKSPACE } from '../src/domain/workspace';
import { clockAt, loadData } from './support/data';

const data = loadData();
const live = makeLiveCheck(data, clockAt('2026-07-14T07:45').now);
const rows = (excluded: Set<string> = new Set(), done: Set<string> = new Set()): BatchRow[] =>
  data.work_items.map((it) => {
    const status = rowStatus(it, EMPTY_WORKSPACE, done.has(it.id), live);
    return { it, done: done.has(it.id), excluded: excluded.has(it.id), status: statusOutOfBatch(status, excluded.has(it.id)) };
  });

describe('the batch', () => {
  it('sends the 58 replies the pipeline put in the batch, per channel as the pipeline counted', () => {
    const split = splitBatch(rows());
    expect(split.included).toHaveLength(data.summary.batch.count);
    expect(Object.fromEntries(perChannel(split.included))).toEqual(data.summary.batch.by_channel);
    expect([split.excluded, split.needYou, split.done].map((l) => l.length)).toEqual([0, 0, 0]);
  });

  it('leaves out what Lena took out and what is done, and lets her tick a taken-out reply again', () => {
    const [a, b] = data.work_items.filter((it) => it.lane === 'batch');
    const split = splitBatch(rows(new Set([a!.id]), new Set([b!.id])));
    expect(split.included).toHaveLength(data.summary.batch.count - 2);
    expect(split.excluded.map((r) => r.it.id)).toEqual([a!.id]);
    expect(split.done.map((r) => r.it.id)).toEqual([b!.id]);
    expect(batchSelectable(split.excluded[0]!)).toBe(true);
    expect(batchSelectable(split.done[0]!)).toBe(false);
  });
});

describe('samples', () => {
  it('draw distinct items, the same for the same seed, others for another seed', () => {
    const ids = data.work_items.filter((it) => it.lane === 'batch').map((it) => it.id);
    const first = sample(ids, 5, 1);
    expect(new Set(first).size).toBe(5);
    expect(sample(ids, 5, 1)).toEqual(first);
    expect(sample(ids, 5, 2)).not.toEqual(first);
    expect(sample(ids.slice(0, 3), 5, 1)).toHaveLength(3);
  });
});
