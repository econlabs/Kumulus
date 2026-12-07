/**
 * The numbers of the Overview pane (SPEC 9), computed for the simulated clock from the data and Lena's work.
 *
 * Every count is in work items (I2). Nothing here decides a rule: lanes, deadlines and checks come from the
 * pipeline; the clock and workspace.db only move items between "open", "done", "in time" and "missed".
 */
import type { Cover, KumulusData, WorkItem } from './types';
import { endOfDay, toMin, type Clock, type Minutes } from './time';
import { STEP_ORDER, stepOf, type Step, type StepId } from './steps';
import { heroMetric, type HeroMetric } from './metric';
import { deadlineMetTimes, isDoneToday, nextOpenDue, workStatus, type IsMet, type MetAt } from './progress';
import type { ItemStateName, WorkspaceView } from './workspace';
import { openRequiredActions } from './caseButtons';

/** One hour of the deadline timeline (chart a): each item counted once, at its earliest deadline. */
export interface HourBucket {
  start: Minutes;
  inTime: string[];
  open: string[];
  missed: string[];
}

/** A hard deadline on the timeline (a diamond). */
export interface HardMark {
  itemId: string;
  title: string;
  kind: string;
  due: Minutes;
  state: 'met' | 'open' | 'missed';
}

export interface StepCount {
  step: Step;
  total: number;
  done: number;
}

export interface Tile {
  id: string;
  label: string;
  count: number;
  /** The Claims filter this tile opens (I7). */
  filter: string;
  note?: string;
}

export interface OverviewModel {
  hero: HeroMetric;
  items: { total: number; storm: number; older: number };
  doneToday: number;
  closed: number;
  overdue: number;
  dueWithin24h: number;
  hardToday: HardMark[];
  timeline: { from: Minutes; to: Minutes; hours: HourBucket[]; marks: HardMark[] };
  steps: StepCount[];
  /** Work items per kind of work today; needYouOpen leaves out what is done. */
  split: { needYou: number; needYouOpen: number; oneApproval: number; nothingToday: number };
  status: Record<ItemStateName, number>;
  coverage: { cover: Cover; count: number }[];
  dontMiss: Tile[];
}

/** Steps where Lena has to act herself, the one-approval step, and the steps with nothing to send today. */
const NEED_YOU: StepId[] = ['today', 'safety', 'overdue', 'confirm_link', 'questions', 'not_covered', 'call', 'lawyer'];
const NOTHING_TODAY: StepId[] = ['follow_up', 'no_action'];

/** The earliest deadline of an item as the pipeline found it (I14), with its kind. */
function earliest(it: WorkItem): { due: Minutes; kind: string } | null {
  return it.next_due ? { due: toMin(it.next_due.due_at), kind: it.next_due.kind } : null;
}

/** Whether a deadline met at `metAt` was in time, is still open, or was missed by `now`. */
function deadlineState(due: Minutes, metAt: Minutes | null, now: Minutes): 'met' | 'open' | 'missed' {
  if (metAt !== null && metAt <= due) return 'met';
  return due < now ? 'missed' : 'open';
}

/** Chart a: one column per hour from `from` to `to`, each item once at its earliest deadline. */
function timeline(items: WorkItem[], metAt: MetAt, clock: Clock, from: Minutes, to: Minutes) {
  const hours: HourBucket[] = [];
  for (let h = from; h < to; h += 60) hours.push({ start: h, inTime: [], open: [], missed: [] });
  for (const it of items) {
    const e = earliest(it);
    if (!e || e.due < from || e.due >= to) continue;
    const bucket = hours[Math.floor((e.due - from) / 60)];
    if (!bucket) continue;
    const state = deadlineState(e.due, metAt(it.id, e.kind), clock.now);
    (state === 'met' ? bucket.inTime : state === 'open' ? bucket.open : bucket.missed).push(it.id);
  }
  const marks: HardMark[] = items.flatMap((it) =>
    it.deadlines
      .filter((d) => d.hard && toMin(d.due_at) >= from && toMin(d.due_at) <= to)
      .map((d) => ({
        itemId: it.id,
        title: d.title,
        kind: d.kind,
        due: toMin(d.due_at),
        state: deadlineState(toMin(d.due_at), metAt(it.id, d.kind), clock.now),
      })),
  );
  return { from, to, hours, marks: marks.sort((a, b) => a.due - b.due) };
}

/** The tiles of "Don't miss" (9.4): where a mistake can hurt someone or escalate. */
function dontMiss(data: KumulusData): Tile[] {
  const W = data.work_items;
  const count = (f: (it: WorkItem) => boolean) => W.filter(f).length;
  return [
    {
      id: 'must_not_drive', label: 'Must not drive', count: count((it) => it.signals.must_not_drive),
      filter: 'must_not_drive', note: `${count((it) => it.storm && it.signals.must_not_drive)} from the storm`,
    },
    { id: 'injury', label: 'Possible injury', count: count((it) => it.signals.injury), filter: 'injury' },
    { id: 'vulnerable', label: 'Vulnerable customer', count: count((it) => !!it.signals.vulnerable), filter: 'vulnerable' },
    { id: 'needs_car', label: 'Needs the car', count: count((it) => it.signals.needs_car.length > 0), filter: 'needs_car' },
    { id: 'callback', label: 'Wants a call', count: count((it) => it.signals.callback_requested), filter: 'callback' },
    { id: 'frustrated', label: 'Frustrated', count: count((it) => it.signals.frustration > 0), filter: 'frustrated' },
    { id: 'confirm_link', label: 'Links to confirm', count: count((it) => it.unconfirmed_links.length > 0), filter: 'confirm_link' },
    {
      id: 'lawyer', label: 'Lawyer letters', count: count((it) => it.deadlines.some((d) => d.kind === 'lawyer_response')),
      filter: 'lawyer',
    },
  ];
}

/** Everything the Overview shows at the clock's time. */
export function overviewModel(data: KumulusData, plan: Step[], ws: WorkspaceView, clock: Clock, chartFrom: Minutes, chartTo: Minutes): OverviewModel {
  const items = data.work_items;
  const metAt = deadlineMetTimes(ws, data.rules.workspace, clock);
  const isMet: IsMet = (id, kind) => metAt(id, kind) !== null;

  const steps = new Map<StepId, StepCount>(plan.map((step) => [step.id, { step, total: 0, done: 0 }]));
  const status: Record<ItemStateName, number> = { open: 0, handled: 0, handed_over: 0, on_hold: 0, closed: 0 };
  let doneToday = 0;
  let overdue = 0;
  let dueWithin24h = 0;
  for (const it of items) {
    const step = stepOf(it, clock, isMet);
    const open = openRequiredActions(it, ws, step, data.rules.workspace, data.rules.thresholds).length;
    const done = isDoneToday(it, step, ws, clock, isMet, open);
    const s = steps.get(step)!;
    s.total++;
    if (done) {
      s.done++;
      doneToday++;
    }
    status[workStatus(it, ws, clock, isMet)]++;
    const due = nextOpenDue(it, isMet);
    if (due !== null && due < clock.now) overdue++;
    else if (due !== null && due <= clock.now + 1440) dueWithin24h++;
  }
  const stepList = STEP_ORDER.map((id) => steps.get(id)!);
  const sum = (ids: StepId[]) => stepList.filter((s) => ids.includes(s.step.id)).reduce((n, s) => n + s.total, 0);
  const end = endOfDay(clock.now);
  const tl = timeline(items, metAt, clock, chartFrom, chartTo);

  return {
    hero: heroMetric(items, ws, clock),
    items: { total: items.length, storm: items.filter((it) => it.storm).length, older: items.filter((it) => !it.storm).length },
    doneToday,
    closed: status.closed,
    overdue,
    dueWithin24h,
    hardToday: tl.marks.filter((m) => m.due >= end - 1440 && m.due < end),
    timeline: tl,
    steps: stepList,
    split: {
      needYou: sum(NEED_YOU),
      needYouOpen: stepList.filter((s) => NEED_YOU.includes(s.step.id)).reduce((n, s) => n + s.total - s.done, 0),
      oneApproval: sum(['batch']),
      nothingToday: sum(NOTHING_TODAY),
    },
    status,
    coverage: (['Teilkasko', 'Vollkasko', 'Haftpflicht'] as Cover[]).map((cover) => ({ cover, count: data.summary.storm_coverage[cover] ?? 0 })),
    dontMiss: dontMiss(data),
  };
}
