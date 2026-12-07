/** The one number (SPEC 13) and how far Lena is (14.5): deadlines met, work status, done today. */
import { describe, expect, it } from 'vitest';
import { heroMetric } from '../src/domain/metric';
import { deadlinesMet, isDoneToday, workStatus } from '../src/domain/progress';
import { stepOf } from '../src/domain/steps';
import { EMPTY_WORKSPACE } from '../src/domain/workspace';
import { formatTime, toMin } from '../src/domain/time';
import { openRequiredActions } from '../src/domain/caseButtons';
import type { WorkspaceView } from '../src/domain/workspace';
import type { WorkItem } from '../src/domain/types';
import { clockAt, loadData } from './support/data';
import { batchApprovedAt, repliesAt } from './support/workspace';

const data = loadData();
const items = data.work_items;
const batchIds = items.filter((it) => stepOf(it) === 'batch').map((it) => it.id);
/** The required steps still open on an item, as the list counts them. */
const openSteps = (it: WorkItem, ws: WorkspaceView, step = stepOf(it)) =>
  openRequiredActions(it, ws, step, data.rules.workspace, data.rules.thresholds).length;

describe('the one number', () => {
  it('is 0 of 189 at 07:45, with the first R7 deadline at 18:34', () => {
    const m = heroMetric(items, EMPTY_WORKSPACE, clockAt('2026-07-14T07:45'));
    expect([m.inTime, m.total, m.open, formatTime(m.nextDue!), m.dueToday]).toEqual([0, 189, 189, '18:34', 129]);
  });

  it('counts the batch approval of 09:30', () => {
    const m = heroMetric(items, repliesAt(batchIds, '2026-07-14T09:30'), clockAt('2026-07-14T09:31'));
    expect([m.inTime, (m.share * 100).toFixed(1)]).toEqual([58, '30.7']);
  });

  it('shows what is missed next morning if only the batch was sent', () => {
    const m = heroMetric(items, repliesAt(batchIds, '2026-07-14T09:30'), clockAt('2026-07-15T08:00'));
    expect([m.inTime, m.missed, m.open]).toEqual([58, 131, 0]);
  });

  it("doesn't count a reply before the clock reaches it, or one with a block flag", () => {
    const ws = repliesAt(batchIds.slice(0, 2), '2026-07-14T09:30');
    const blocked = { ...ws, messages: [{ ...ws.messages[0]!, blockFlags: ['OPEN_SLOT'] }, ws.messages[1]!] };
    expect(heroMetric(items, ws, clockAt('2026-07-14T09:00')).inTime).toBe(0);
    expect(heroMetric(items, blocked, clockAt('2026-07-14T10:00')).inTime).toBe(1);
  });
});

describe('progress', () => {
  const rules = data.rules.workspace;

  it('meets R7 with a reply and only the deadlines rules.json allows with a handover', () => {
    const injury = items.find((it) => it.deadlines.some((d) => d.kind === 'personenschaden_handover'))!;
    const ws = {
      ...repliesAt([batchIds[0]!], '2026-07-14T09:30'),
      handovers: [
        { id: 'APP-INT-0001', actionId: 9, itemId: injury.id, toTeam: 'personenschaden' as const, at: toMin('2026-07-14T09:00'),
          body: 'Handover', answersDeadline: 'personenschaden_handover' },
        { id: 'APP-INT-0002', actionId: 10, itemId: injury.id, toTeam: 'team_lead' as const, at: toMin('2026-07-14T09:05'),
          body: 'Handover', answersDeadline: 'reply_sla' },
      ],
    };
    const met = deadlinesMet(ws, rules, clockAt('2026-07-14T10:00'));
    expect(met(batchIds[0]!, 'reply_sla')).toBe(true);
    expect(met(injury.id, 'personenschaden_handover')).toBe(true);
    expect(met(injury.id, 'reply_sla')).toBe(false);
  });

  it('starts the day with every item open and nothing done', () => {
    const clock = clockAt('2026-07-14T07:45');
    const met = deadlinesMet(EMPTY_WORKSPACE, rules, clock);
    expect(items.every((it) => workStatus(it, EMPTY_WORKSPACE, clock, met) === 'open')).toBe(true);
    expect(items.filter((it) => isDoneToday(it, stepOf(it, clock), EMPTY_WORKSPACE, clock, met, openSteps(it, EMPTY_WORKSPACE, stepOf(it, clock)))).length).toBe(0);
  });

  it('counts a batch approval (each Dekra request, then the reply) as handled and done today', () => {
    const clock = clockAt('2026-07-14T10:00');
    const ws = batchApprovedAt(batchIds, '2026-07-14T09:30');
    const met = deadlinesMet(ws, rules, clock);
    const batch = items.filter((it) => batchIds.includes(it.id));
    expect(batch.every((it) => workStatus(it, ws, clock, met) === 'handled')).toBe(true);
    expect(batch.filter((it) => isDoneToday(it, 'batch', ws, clock, met, openSteps(it, ws, 'batch'))).length).toBe(58);
  });

  it('never finishes a case on one step while another is open: a reply alone leaves the Dekra request open', () => {
    const clock = clockAt('2026-07-14T10:00');
    const ws = repliesAt(batchIds, '2026-07-14T09:30');
    const met = deadlinesMet(ws, rules, clock);
    const batch = items.filter((it) => batchIds.includes(it.id));
    expect(batch.every((it) => openSteps(it, ws, 'batch') === 1)).toBe(true);
    expect(batch.filter((it) => isDoneToday(it, 'batch', ws, clock, met, openSteps(it, ws, 'batch'))).length).toBe(0);
  });
});
