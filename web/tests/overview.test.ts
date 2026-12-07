/** The Overview pane's numbers (SPEC 9.3, 9.4) at 07:45 and after the batch approval. */
import { describe, expect, it } from 'vitest';
import { overviewModel } from '../src/domain/overview';
import { workPlan } from '../src/domain/steps';
import { EMPTY_WORKSPACE } from '../src/domain/workspace';
import { formatTime, toMin } from '../src/domain/time';
import { clockAt, loadData } from './support/data';
import { batchApprovedAt } from './support/workspace';

const data = loadData();
const plan = workPlan(data.rules.thresholds);
const from = toMin('2026-07-14T08:00');
const to = toMin('2026-07-15T08:00');
const at0745 = overviewModel(data, plan, EMPTY_WORKSPACE, clockAt('2026-07-14T07:45'), from, to);

describe('Overview at 07:45', () => {
  it('fills the KPI strip', () => {
    expect(at0745.items).toEqual({ total: 249, storm: 189, older: 60 });
    expect([at0745.doneToday, at0745.closed, at0745.overdue, at0745.dueWithin24h]).toEqual([0, 0, 21, 191]);
    expect(at0745.hardToday.map((h) => formatTime(h.due))).toEqual(['12:00', '17:12', '23:59']);
  });

  it('spreads the deadlines over the hours: calm morning, busy evening', () => {
    const sum = (a: string, b: string) =>
      at0745.timeline.hours
        .filter((h) => h.start >= toMin(a) && h.start < toMin(b))
        .reduce((n, h) => n + h.open.length + h.inTime.length + h.missed.length, 0);
    expect([
      sum('2026-07-14T08:00', '2026-07-14T18:00'),
      sum('2026-07-14T18:00', '2026-07-15T00:00'),
      sum('2026-07-15T00:00', '2026-07-15T05:00'),
      sum('2026-07-15T05:00', '2026-07-15T08:00'),
    ]).toEqual([2, 129, 16, 44]);
    expect(at0745.timeline.hours.length).toBe(24);
  });

  it('counts the work plan by step and splits the day', () => {
    expect(Object.fromEntries(at0745.steps.map((s) => [s.step.id, s.total]))).toEqual({
      today: 3, safety: 46, overdue: 15, batch: 58, confirm_link: 3, questions: 49, not_covered: 20, call: 18, lawyer: 4,
      follow_up: 15, no_action: 18,
    });
    expect(at0745.split).toEqual({ needYou: 158, needYouOpen: 158, oneApproval: 58, nothingToday: 33 });
    expect(at0745.status).toEqual({ open: 249, handled: 0, handed_over: 0, on_hold: 0, closed: 0 });
  });

  it("shows coverage and what Lena mustn't miss", () => {
    expect(at0745.coverage.map((c) => c.count)).toEqual([84, 77, 28]);
    expect(Object.fromEntries(at0745.dontMiss.map((t) => [t.id, t.count]))).toEqual({
      must_not_drive: 46, injury: 1, vulnerable: 1, needs_car: 38, callback: 26, frustrated: 45, confirm_link: 11, lawyer: 4,
    });
  });
});

describe('Overview after the batch approval at 09:30', () => {
  const batchIds = data.work_items.filter((it) => it.lane === 'batch').map((it) => it.id);
  const m = overviewModel(data, plan, batchApprovedAt(batchIds, '2026-07-14T09:30'), clockAt('2026-07-14T10:00'), from, to);

  it('counts the 58 replies as done today and in time', () => {
    expect([m.doneToday, m.status.handled, m.hero.inTime]).toEqual([58, 58, 58]);
    expect(m.steps.find((s) => s.step.id === 'batch')).toMatchObject({ total: 58, done: 58 });
    expect(m.timeline.hours.reduce((n, h) => n + h.inTime.length, 0)).toBe(58);
  });
});
