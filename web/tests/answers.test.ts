/** Answer once (SPEC 12.2, D6) on the real data: which replies an answer reaches and what it does to each. */
import { describe, expect, it } from 'vitest';
import { answerProblem, answerTargets, previewAnswer } from '../src/domain/answers';
import { makeLiveCheck } from '../src/domain/reply';
import { customerMessage } from '../src/domain/caseState';
import { EMPTY_WORKSPACE } from '../src/domain/workspace';
import { clockAt, loadData } from './support/data';

const data = loadData();
const live = makeLiveCheck(data, clockAt('2026-07-14T07:45').now);
const cluster = (intent: string) => data.summary.question_clusters.find((c) => c.intent === intent)!;
const notDone = () => false;

describe('the replies an answer reaches', () => {
  it('are the prepared replies with an open part of its type, as the pipeline counted them', () => {
    for (const c of data.summary.question_clusters) {
      const { prepared, own } = answerTargets(data.work_items, EMPTY_WORKSPACE, c.intent, notDone);
      expect(prepared.map((it) => it.id).sort()).toEqual([...c.work_items_with_slot].sort());
      expect(own).toEqual([]);
    }
  });

  it("leave out done cases, and only offer the answer to Lena's own texts", () => {
    const c = cluster('can_drive');
    const [first, second] = c.work_items_with_slot;
    const own = customerMessage(data.work_items.find((it) => it.id === second)!)!.text.replace('Hello', 'Good morning');
    const ws = { ...EMPTY_WORKSPACE, texts: new Map([[second!, own]]) };
    const t = answerTargets(data.work_items, ws, 'can_drive', (id) => id === first);
    expect(t.prepared.map((it) => it.id)).not.toContain(first);
    expect(t.own.map((it) => it.id)).toEqual([second]);
  });
});

describe('the preview of an answer', () => {
  it('checks every reply with the answer filled in and counts the flags per reply', () => {
    const c = cluster('flat_amount');
    const { prepared } = answerTargets(data.work_items, EMPTY_WORKSPACE, c.intent, notDone);
    const p = previewAnswer(prepared, EMPTY_WORKSPACE, c.intent, c.answer!.text, live);
    expect(p.results).toHaveLength(prepared.length);
    expect(p.byStatus.ready + p.byStatus.needs_you + p.byStatus.blocked).toBe(prepared.length);
    expect(p.byStatus.ready).toBeGreaterThan(0);
    expect(p.results.every((r) => r.text.includes(c.answer!.text) && !r.text.includes('[[LENA#flat_amount'))).toBe(true);
    for (const f of p.flags) expect(f.items.every((id) => p.results.find((r) => r.it.id === id)!.flags.some((g) => g.id === f.id))).toBe(true);
  });

  it('keeps the part open while the answer is empty', () => {
    const c = cluster('premium');
    const { prepared } = answerTargets(data.work_items, EMPTY_WORKSPACE, c.intent, notDone);
    const p = previewAnswer(prepared, EMPTY_WORKSPACE, c.intent, '  ', live);
    expect(p.byStatus.ready).toBe(0);
    expect(p.flags.find((f) => f.id === 'OPEN_SLOT')?.items).toHaveLength(prepared.length);
  });

  it('names what keeps an answer from being approved', () => {
    expect(answerProblem('')).toMatch(/Write/);
    expect(answerProblem('[[LENA: decide]]')).toMatch(/LENA/);
    expect(answerProblem(cluster('premium').answer!.text)).toBeNull();
  });
});
