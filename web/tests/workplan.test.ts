/** The work plan (SPEC 3, 10): steps, the pull into step 1, sorting, grouping tabs and deadline alerts. */
import { describe, expect, it } from 'vitest';
import { STEP_ORDER, dueOf, hasUnconfirmedLink, stepOf, workPlan } from '../src/domain/steps';
import { comparator } from '../src/domain/sorting';
import { GROUP_TABS, groupItems, inTab, isGroupBy, sortFor } from '../src/domain/grouping';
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
      today: 3, safety: 46, overdue: 12, batch: 58, confirm_link: 3, questions: 49, not_covered: 20, call: 18, lawyer: 4,
      follow_up: 18, no_action: 18,
    });
  });

  it('splits the day into "need Lena", "one approval" and "nothing to send today"', () => {
    const needYou = ['today', 'safety', 'overdue', 'confirm_link', 'questions', 'not_covered', 'call', 'lawyer'];
    expect([
      items.filter((it) => needYou.includes(stepOf(it))).length,
      items.filter((it) => stepOf(it) === 'batch').length,
      items.filter((it) => ['follow_up', 'no_action'].includes(stepOf(it))).length,
    ]).toEqual([155, 58, 36]);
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

  it('puts the three hard deadlines first, by time', () => {
    expect(sorted.slice(0, 3).map((it) => it.next_hard_due?.due_at.slice(11))).toEqual(['12:00', '17:12', '23:59']);
  });

  it('never goes back to an earlier step', () => {
    const rank = (id: string) => STEP_ORDER.indexOf(stepOf(items.find((x) => x.id === id)!));
    expect(sorted.every((it, i) => i === 0 || rank(sorted[i - 1]!.id) <= rank(it.id))).toBe(true);
  });
});

describe('grouping tabs', () => {
  const labels = Object.fromEntries(data.summary.question_clusters.map((c) => [c.intent, c.label]));
  const sizes = (by: (typeof GROUP_TABS)[number]['id']) =>
    Object.fromEntries(groupItems(items, by, 'urgency', at0745, plan, { questionLabels: labels }).map((g) => [g.id, g.items.length]));

  it('groups by due bucket at 07:45', () => {
    expect(sizes('due')).toEqual({ overdue: 21, later_today: 131, tomorrow: 60, none: 37 });
  });

  it('has three tabs: work plan, due and questions (I26)', () => {
    expect(GROUP_TABS.map((t) => t.title)).toEqual(['Work plan', 'Due', 'Questions']);
    expect(isGroupBy('channel')).toBe(false);
  });

  it('sorts Due by deadline whatever the chosen sort: the most overdue first', () => {
    const overdue = groupItems(items, 'due', 'urgency', at0745, plan).find((g) => g.id === 'overdue')!;
    const due = overdue.items.map((it) => dueOf(it)!);
    expect(due.every((d, i) => i === 0 || due[i - 1]! <= d)).toBe(true);
    expect(overdue.items[0]?.id).toBe('KS-26-106590');
    // The work plan keeps the urgency order: the hard deadline of step 1 still leads the step.
    expect(sortFor('plan', 'urgency')).toBe('urgency');
  });

  it('lists only items with an open question under Questions, the most frequent first', () => {
    const q = groupItems(items, 'question', 'urgency', at0745, plan, { questionLabels: labels });
    expect([q[0]?.title, q[0]?.items.length]).toEqual(['Please call me', 26]);
    expect(q.some((g) => g.id === 'none')).toBe(false);
    expect(q.every((g) => g.items.every((it) => it.open_questions.length > 0))).toBe(true);
    expect(new Set(q.flatMap((g) => g.items.map((it) => it.id))).size).toBe(items.filter((it) => inTab(it, 'question')).length);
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
