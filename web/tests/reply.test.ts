/**
 * The reply of a case as it stands now (reply.ts): approved answers fill their slots (D6, P4), Lena's own text is
 * never overwritten, and the status follows the flags of the text that would go out (10.2, 14.4).
 */
import { describe, expect, it } from 'vitest';
import { currentReply, makeLiveCheck, replyFlags, replyStatus, rowStatus } from '../src/domain/reply';
import { customerMessage } from '../src/domain/caseState';
import { parseSlots } from '../src/domain/placeholders';
import { EMPTY_WORKSPACE, type WorkspaceView } from '../src/domain/workspace';
import type { WorkItem } from '../src/domain/types';
import { clockAt, loadData } from './support/data';

const data = loadData();
const now = clockAt('2026-07-14T07:45').now;
const live = makeLiveCheck(data, now);
const answerOf = (intent: string) => data.summary.question_clusters.find((c) => c.intent === intent)!.answer!.text;
const approved = (...intents: string[]): WorkspaceView => ({
  ...EMPTY_WORKSPACE,
  answers: new Map(intents.map((i) => [i, { intent: i, text: answerOf(i), actionId: 1, at: now }])),
});
const statusIn = (it: WorkItem, ws: WorkspaceView) => rowStatus(it, ws, false, live);
const slotKeys = (it: WorkItem) => parseSlots(customerMessage(it)?.text ?? '').map((s) => s.key);

/** An item whose reply has exactly one slot, of a type that answer once fills, and nothing else to do. */
const single = data.work_items.find((it) => {
  const msg = customerMessage(it);
  const keys = slotKeys(it);
  return msg && keys.length === 1 && keys[0] === 'flat_amount' && !msg.before_sending.length && it.unconfirmed_links.length === 0;
})!;

describe('the prepared reply', () => {
  it('is the pipeline text with the pipeline flags while nothing changed', () => {
    for (const it of data.work_items.slice(0, 60)) {
      const reply = currentReply(it, EMPTY_WORKSPACE);
      expect(reply.source).toBe('prepared');
      expect(reply.text).toBe(customerMessage(it)?.text ?? '');
      if (reply.msg?.check) expect(replyFlags(reply, it, EMPTY_WORKSPACE, live)).toEqual(reply.msg.check.flags);
    }
  });

  it('counts open parts as "Needs you", not as a fault of the text', () => {
    expect(single).toBeDefined();
    expect(statusIn(single, EMPTY_WORKSPACE)).toBe('needs_you');
  });
});

describe('answer once (D6)', () => {
  it('fills the slot of its type in every prepared reply and lets the reply go when every check passes', () => {
    const ws = approved('flat_amount');
    const reply = currentReply(single, ws);
    expect([reply.source, parseSlots(reply.text).length, reply.text.includes(answerOf('flat_amount'))]).toEqual(['answers', 0, true]);
    expect(statusIn(single, ws)).toBe('ready');
  });

  it('leaves the slots of other types open', () => {
    const two = data.work_items.find((it) => new Set(slotKeys(it)).size >= 2)!;
    const [first, second] = [...new Set(slotKeys(two))];
    const reply = currentReply(two, approved(first!));
    expect(parseSlots(reply.text).map((s) => s.key)).toContain(second);
    expect(statusIn(two, approved(first!))).not.toBe('ready');
  });

  it("never overwrites Lena's own text, and says that an approved answer is available", () => {
    const own = customerMessage(single)!.text.replace('Hello', 'Good morning');
    const ws = { ...approved('flat_amount'), texts: new Map([[single.id, own]]) };
    const reply = currentReply(single, ws);
    expect([reply.source, reply.text, reply.answersAvailable]).toEqual(['lena', own, ['flat_amount']]);
    expect(replyStatus(single, reply, replyFlags(reply, single, ws, live))).toBe('needs_you');
  });

  it('makes more replies ready, and none ready that a check would stop', () => {
    const all = approved(...data.summary.question_clusters.filter((c) => c.answer?.text).map((c) => c.intent));
    const count = (ws: WorkspaceView) => data.work_items.filter((it) => statusIn(it, ws) === 'ready').length;
    expect(count(all)).toBeGreaterThan(count(EMPTY_WORKSPACE));
    for (const it of data.work_items) {
      const reply = currentReply(it, all);
      if (statusIn(it, all) !== 'ready' || reply.source !== 'answers') continue;
      const flags = replyFlags(reply, it, all, live);
      expect(flags.filter((f) => f.severity !== 'info')).toEqual([]);
    }
  });
});
