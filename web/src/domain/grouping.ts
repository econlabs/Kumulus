/**
 * How the Claims list is grouped (SPEC 10.1, I30): one list, the work plan. Its steps already put first what goes
 * wrong if it waits and sort by the clock inside each step, so a second or third view of the same 249 cases (the
 * tabs Due and Questions until 7 Dec) only showed every case in another place. Deadlines are a filter and a sort
 * (filters.ts, sorting.ts); channel, cover and district are filters.
 *
 * Answer once (12.2) groups the cases with an open question by question type, for that task only; there an item
 * can sit in several groups.
 */
import type { WorkItem } from './types';
import type { Clock } from './time';
import { STEP_RANK, stepById, stepOf, type MetCheck, type Step, type StepId } from './steps';
import { comparator, type SortBy } from './sorting';

/** 'plan': the work plan's steps (the list); 'question': by question type (answer once only). */
export type GroupBy = 'plan' | 'question';

export interface Group {
  id: string;
  title: string;
  hint?: string;
  items: WorkItem[];
}

/** The district as the pipeline names it (aliases merged, P13). */
export const districtOf = (it: WorkItem): string => it.district || 'Unknown';

/** The group of items Lena put on hold: last in the list, collapsed (10.2). */
export const ON_HOLD_GROUP = 'on_hold';

/** The group keys an item belongs to. */
function keysOf(it: WorkItem, by: GroupBy, clock: Clock, isMet?: MetCheck): string[] {
  switch (by) {
    case 'plan':
      return [stepOf(it, clock, isMet)];
    case 'question':
      return [...new Set(it.open_questions.map((q) => q.id))];
  }
}

/** The title of a group. */
function titleOf(by: GroupBy, id: string, plan: Step[], questionLabels: Record<string, string>): string {
  if (id === ON_HOLD_GROUP) return 'On hold';
  switch (by) {
    case 'plan': {
      const s = stepById(plan, id as StepId);
      return `${s.n} ${s.title}`;
    }
    case 'question':
      return questionLabels[id] ?? id;
  }
}

/** Group and sort the items. By question, an item without an open question is left out. */
export function groupItems(
  items: WorkItem[],
  by: GroupBy,
  sort: SortBy,
  clock: Clock,
  plan: Step[],
  opts: {
    questionLabels?: Record<string, string>;
    isDone?: (id: string) => boolean;
    /** Deadlines Lena met pull nothing into step 1. */
    isMet?: MetCheck;
    /** Items on hold leave their group for "On hold" (a hold never hides a deadline: pulled items stay). */
    onHold?: (it: WorkItem) => boolean;
  } = {},
): Group[] {
  const buckets = new Map<string, WorkItem[]>();
  for (const it of items) {
    if (by === 'question' && it.open_questions.length === 0) continue;
    const pulled = stepOf(it, clock, opts.isMet) === 'today';
    const keys = opts.onHold?.(it) && !pulled ? [ON_HOLD_GROUP] : keysOf(it, by, clock, opts.isMet);
    for (const k of keys) {
      const list = buckets.get(k) ?? [];
      list.push(it);
      buckets.set(k, list);
    }
  }
  const cmp = comparator(sort, clock, opts.isDone, opts.isMet);
  const groups: Group[] = [...buckets].map(([id, list]) => ({
    id,
    title: titleOf(by, id, plan, opts.questionLabels ?? {}),
    items: list.sort(cmp),
  }));
  const order: (g: Group) => number =
    by === 'plan' ? (g) => STEP_RANK.get(g.id as StepId) ?? 99 : (g) => -g.items.length; // questions: the most asked first
  const last = (g: Group) => (g.id === ON_HOLD_GROUP ? 1 : 0);
  return groups.sort((a, b) => last(a) - last(b) || order(a) - order(b) || a.title.localeCompare(b.title));
}
