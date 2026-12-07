/** The record of the day (SPEC 14.6): kinds, the undo rule, filters, re-attaching after new data, CSV, handover. */
import { describe, expect, it } from 'vitest';
import { activityCsv, audienceOf, canUndo, caseResolver, kindOf, parseActivityFilters, passesActivity } from '../src/domain/activity';
import { handoverText } from '../src/domain/handover';
import { describe as describeEntry } from '../src/copy/activity';
import { writeActions, undoAction } from '../src/db/writes';
import type { NewAction } from '../src/db/actions';
import { toWorkspaceView } from '../src/db/view';
import { stepOf, workPlan } from '../src/domain/steps';
import { toMin } from '../src/domain/time';
import { newWorkspace, readRows } from './support/workspaceDb';
import { clockAt, loadData } from './support/data';

const data = loadData();
const items = new Map(data.work_items.map((it) => [it.id, it]));
const [A, B] = data.work_items.filter((it) => it.lane === 'batch');
const base = (itemId: string, atSim: string) => ({ itemId, claimIds: items.get(itemId)?.claim_ids ?? [itemId], atSim, dataVersion: 'test' });
const reply = (itemId: string, atSim: string, batchId: string | null = null, claimIds?: string[]): NewAction => ({
  ...base(itemId, atSim), ...(claimIds ? { claimIds } : {}), type: 'send_reply', batchId,
  message: { channel: 'app', toParty: 'customer', recipient: 'Kumulus app', subject: null, body: 'Hello, "you", and\nbye', provenance: 'template', check: { verdict: 'ok', flags: [], open_slots: 0 } },
});

/** A morning: two replies in a batch, a hold with a reason, a call, a handover, an answer approved twice, one undo. */
async function morning() {
  const { db } = await newWorkspace();
  writeActions(db, [reply(A!.id, '2026-07-14T08:05', 'B1'), reply(B!.id, '2026-07-14T08:05', 'B1')], 'now');
  writeActions(db, [{ ...base(A!.id, '2026-07-14T08:10'), type: 'hold', until: '2026-07-15T08:00', reason: 'Customer abroad, back Wednesday' }], 'now');
  writeActions(db, [{ ...base(B!.id, '2026-07-14T08:20'), type: 'log_call', message: { channel: 'call', toParty: 'customer', recipient: null, subject: null, body: 'Agreed Dekra visit Thursday', provenance: 'lena', check: { verdict: 'ok', flags: [], open_slots: 0 } } }], 'now');
  writeActions(db, [{ ...base(B!.id, '2026-07-14T08:30'), type: 'send_internal', handover: { toTeam: 'workshop', subject: 'Reparaturfreigabe', body: 'Approved', answersDeadline: 'repair_approval' } }], 'now');
  const approve = (text: string, atSim: string): NewAction => ({ type: 'approve_answer', itemId: null, claimIds: [], intent: 'premium', text, atSim, dataVersion: 'test' });
  writeActions(db, [approve('First', '2026-07-14T08:40')], 'now');
  writeActions(db, [approve('Second', '2026-07-14T08:41')], 'now');
  undoAction(db, 7, '2026-07-14T08:42', 'now', 'test');
  return toWorkspaceView(readRows(db));
}

describe('kinds and audiences', () => {
  it('names every action of the morning', async () => {
    const ws = await morning();
    expect(ws.activity.map(kindOf)).toEqual(['reply', 'reply', 'state', 'call', 'handover', 'answer', 'answer', 'undo']);
    expect(ws.activity.map(audienceOf)).toEqual(['customer', 'customer', 'internal', 'customer', 'internal', 'internal', 'internal', 'internal']);
    const labels = Object.fromEntries(data.summary.question_clusters.map((c) => [c.intent, c.label]));
    expect(describeEntry(ws.activity[4]!, data.rules.workspace, labels)).toBe('Handover to Workshop: Reparaturfreigabe');
    expect(describeEntry(ws.activity[5]!, data.rules.workspace, labels)).toMatch(/^Answer approved once: Will my premium go up/);
  });
});

describe('undo (14.6)', () => {
  it('is offered while nothing later on the same case stands', async () => {
    const ws = await morning();
    const undoable = ws.activity.map((e) => canUndo(e, ws.activity));
    // A's reply has A's hold after it; B's reply has B's call and handover after it; the last of each can go.
    expect(undoable).toEqual([false, false, true, false, true, true, false, false]);
  });
});

describe('filters', () => {
  it('narrow the log by kind, audience, batch and step', async () => {
    const ws = await morning();
    const clock = clockAt('2026-07-14T09:00');
    const step = (id: string) => stepOf(items.get(id)!, clock);
    const ids = (q: string) => ws.activity.filter((e) => passesActivity(e, parseActivityFilters(new URLSearchParams(q)), step, e.itemId)).map((e) => e.id);
    expect(ids('batch=B1')).toEqual([1, 2]);
    expect(ids('kind=handover')).toEqual([5]);
    expect(ids('to=customer')).toEqual([1, 2, 4]);
    expect(ids('step=batch')).toEqual([1, 2, 3, 4, 5]);
  });
});

describe('after new data (I18)', () => {
  it('finds the case by its claims, else reports it not found', () => {
    const resolve = caseResolver(data, items);
    const merged = data.work_items.find((it) => it.duplicate_claim_ids.length)!;
    expect(resolve(merged.id, merged.claim_ids)).toBe(merged.id);
    expect(resolve('KS-OLD-ID', [merged.duplicate_claim_ids[0]!])).toBe(merged.id);
    expect(resolve('KS-GONE', ['KS-GONE'])).toBeNull();
    expect(resolve(null, [])).toBeNull();
  });
});

describe('re-attaching Lena\'s rows (I18)', () => {
  it('moves rows to the case that now holds their claims and keeps the rest in Activity as not found', async () => {
    const merged = data.work_items.find((it) => it.duplicate_claim_ids.length)!;
    const { db } = await newWorkspace();
    // Written on a case id that this data no longer has, but carrying a claim of the merged case.
    writeActions(db, [reply('KS-OLD-ID', '2026-07-14T08:05', null, ['KS-OLD-ID', merged.duplicate_claim_ids[0]!])], 'now');
    writeActions(db, [{ ...base('KS-GONE', '2026-07-14T08:06'), type: 'hold', until: '2026-07-15T08:00', reason: 'x' }], 'now');
    const ws = toWorkspaceView(readRows(db), caseResolver(data, items));
    expect(ws.messages.map((m) => m.itemId)).toEqual([merged.id]);
    expect(ws.states.size).toBe(0);
    expect(ws.activity.map((e) => [e.itemId, e.caseId])).toEqual([['KS-OLD-ID', merged.id], ['KS-GONE', null]]);
  });
});

describe('CSV', () => {
  it('has one row per action and quotes commas, quotes and line breaks', async () => {
    const ws = await morning();
    const csv = activityCsv(ws.activity, caseResolver(data, items), items, (e) => e.type);
    const lines = csv.trimEnd().split('\r\n');
    expect(lines[0]).toMatch(/^action_id,simulated_time,real_time,type,what,work_item,customer,/);
    expect(csv).toContain('"Hello, ""you"", and\nbye"');
    expect(csv.match(/^\d+,2026-07-14T/gm)).toHaveLength(ws.activity.length);
  });
});

describe('handover (E4)', () => {
  it('lists open work by step, hard deadlines left, holds and notes', async () => {
    const ws = await morning();
    const now = toMin('2026-07-14T09:00');
    const plan = workPlan(data.rules.thresholds);
    const text = handoverText({
      handler: 'Lena Huber', now, total: 249, doneToday: 2, closed: 0,
      open: [{ step: plan.find((s) => s.id === 'today')!, items: data.work_items.filter((it) => it.lane === 'today') }],
      hardLeft: [{ due: toMin('2026-07-14T17:12'), title: 'Personenschaden handover', it: data.work_items.find((it) => it.lane === 'today')! }],
      holds: [{ it: A!, until: toMin('2026-07-15T08:00'), reason: 'Customer abroad, back Wednesday' }],
      record: ws.activity.filter((e) => !e.undone && e.type !== 'undo'),
      caseOf: (e) => (e.itemId ? items.get(e.itemId) ?? null : null),
    });
    expect(text).toMatch(/^Handover from Lena Huber, Tue 14 Jul, 09:00 \(simulated time\)/);
    expect(text).toContain('Done today: 2 of 249 work items.');
    expect(text).toMatch(/ {2}1 Due now: 3 \(KS-26-/);
    expect(text).toContain('17:12 Personenschaden handover: ');
    expect(text).toContain(`${A!.id}, ${A!.customer.name} until Wed 15 Jul, 08:00: Customer abroad, back Wednesday`);
    expect(text).toContain('Call: Agreed Dekra visit Thursday');
    expect(text).toContain('On hold: Customer abroad, back Wednesday');
  });
});
