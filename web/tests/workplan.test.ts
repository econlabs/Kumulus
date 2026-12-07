/** The work plan (SPEC 3, 10): steps, the pull into step 1, sorting, the one list, deadline filters and alerts. */
import { describe, expect, it } from 'vitest';
import { STEP_ORDER, hasUnconfirmedLink, stepOf, workPlan } from '../src/domain/steps';
import { comparator } from '../src/domain/sorting';
import { groupItems } from '../src/domain/grouping';
import { parseFilters, passes } from '../src/domain/filters';
import { nextOpenDue } from '../src/domain/progress';
import { deadlineAlerts, hardDeadlinesToday, nextHardDeadline } from '../src/domain/alerts';
import { formatTime } from '../src/domain/time';
import { clockAt, loadData } from './support/data';

const data = loadData();
const items = data.work_items;
const plan = workPlan(data.rules.thresholds);
const at0745 = clockAt('2026-07-14T07:45');
const nothingMet = () => false;
const countBy = <T,>(xs: T[], f: (x: T) => string) =>
  xs.reduce<Record<string, number>>((acc, x) => ((acc[f(x)] = (acc[f(x)] ?? 0) + 1), acc), {});

describe('work plan', () => {
  it('has the steps in the order of D-2, with texts from config.yaml', () => {
    expect(plan.map((s) => s.id)).toEqual(STEP_ORDER);
    expect(plan[0]?.why).toContain(`next ${data.rules.thresholds.due_now_window_minutes / 60} hours`);
  });

  it('puts every item in the step the pipeline chose', () => {
    expect(countBy(items, (it) => stepOf(it))).toEqual({
      today: 3, safety: 46, overdue: 15, batch: 58, confirm_link: 3, questions: 49, not_covered: 20, call: 18, lawyer: 4,
      follow_up: 15, no_action: 18,
    });
  });

  it('splits the day into "need Lena", "one approval" and "nothing to send today"', () => {
    const needYou = ['today', 'safety', 'overdue', 'confirm_link', 'questions', 'not_covered', 'call', 'lawyer'];
    expect([
      items.filter((it) => needYou.includes(stepOf(it))).length,
      items.filter((it) => stepOf(it) === 'batch').length,
      items.filter((it) => ['follow_up', 'no_action'].includes(stepOf(it))).length,
    ]).toEqual([158, 58, 33]);
  });

  it('pulls items into step 1 as the clock moves (D-12, D-14)', () => {
    const inStep1 = (t: string) => items.filter((it) => stepOf(it, clockAt(t)) === 'today').length;
    expect([inStep1('2026-07-14T07:45'), inStep1('2026-07-14T16:30'), inStep1('2026-07-14T17:30'), inStep1('2026-07-14T18:40')])
      .toEqual([3, 3, 29, 60]);
    expect(stepOf(items.find((it) => it.id === 'KS-26-107629')!, clockAt('2026-07-17T08:00'))).toBe('today');
  });

  it('marks the links Lena must confirm (D-11) where the pipeline found them', () => {
    expect(countBy(items.filter(hasUnconfirmedLink), (it) => stepOf(it))).toEqual({
      confirm_link: 3, questions: 4, safety: 3, not_covered: 1,
    });
  });
});

describe('sorting', () => {
  const sorted = [...items].sort(comparator('urgency', at0745));

  it('puts step 1 first, by the Due column: the overdue reply, then 12:00, then 17:12 (I33)', () => {
    expect(sorted.slice(0, 3).map((it) => it.id)).toEqual(['KS-26-104413', 'KS-26-104234', 'KS-26-104111']);
    expect(sorted.slice(0, 3).map((it) => it.next_due?.due_at.slice(11))).toEqual(['00:00', '12:00', '17:12']);
  });

  it('never goes back to an earlier step', () => {
    const rank = (id: string) => STEP_ORDER.indexOf(stepOf(items.find((x) => x.id === id)!));
    expect(sorted.every((it, i) => i === 0 || rank(sorted[i - 1]!.id) <= rank(it.id))).toBe(true);
  });
});

describe('one list (I30)', () => {
  const labels = Object.fromEntries(data.summary.question_clusters.map((c) => [c.intent, c.label]));

  it('groups every case by its step, in the order of the work plan', () => {
    const groups = groupItems(items, 'plan', 'urgency', at0745, plan);
    expect(groups.map((g) => g.id)).toEqual(STEP_ORDER);
    expect(groups.reduce((n, g) => n + g.items.length, 0)).toBe(249);
  });

  it('filters the 21 overdue cases the deadline bar counts, wherever they are in the plan', () => {
    const facts = (it: (typeof items)[number]) => ({ step: stepOf(it, at0745), status: 'ready' as const, nextDue: nextOpenDue(it, nothingMet) });
    const overdue = items.filter((it) => passes(it, facts(it), parseFilters(new URLSearchParams('due=overdue')), at0745.now));
    expect(overdue.length).toBe(21);
    // Since I32 the late payouts sit in step 3 with the other customers waiting too long.
    expect(countBy(overdue, (it) => stepOf(it, at0745))).toEqual({ today: 1, safety: 1, overdue: 15, lawyer: 4 });
  });

  it('groups by question type only to answer once, the most frequent first', () => {
    const q = groupItems(items, 'question', 'urgency', at0745, plan, { questionLabels: labels });
    expect([q[0]?.title, q[0]?.items.length]).toEqual(['Please call me', 26]);
    expect(q.every((g) => g.items.every((it) => it.open_questions.length > 0))).toBe(true);
    expect(new Set(q.flatMap((g) => g.items.map((it) => it.id))).size).toBe(items.filter((it) => it.open_questions.length > 0).length);
  });
});

describe('deadline alerts (D-13)', () => {
  it('shows every overdue deadline at 07:45, none of them hard', () => {
    const al = deadlineAlerts(items, at0745, nothingMet);
    expect([al.length, al.filter((a) => a.hard).length]).toEqual([21, 0]);
  });

  it('puts the repair approval first at 10:30', () => {
    expect(deadlineAlerts(items, clockAt('2026-07-14T10:30'), nothingMet)[0]?.title.slice(0, 31)).toBe('Send the repair approval (Repar');
  });

  it('names the next hard deadline and the hard deadlines of the day', () => {
    expect(nextHardDeadline(items, at0745, nothingMet)?.title).toContain('Reparaturfreigabe');
    expect(hardDeadlinesToday(items, at0745).map((x) => formatTime(x.due))).toEqual(['12:00', '17:12', '23:59']);
  });
});
