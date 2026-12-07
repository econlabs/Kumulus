/**
 * The grouping tabs of the Claims list (SPEC 10.1, decision D2 as revised by I26): work plan, due and questions.
 *
 * A tab earns its place only if its groups change what Lena does next: the work plan is the order of the morning,
 * Due is the safety net for deadlines, and Questions lets her answer one question once for every customer who
 * asked it. Channel, cover and district change nothing she does; they are filters (filters.ts), not tabs.
 * Only the questions tab lets an item sit in several groups, and it lists only items with an open question.
 */
import type { WorkItem } from './types';
import { DUE_BUCKET_RANK, dueBucket, dueBuckets, type Clock } from './time';
import { STEP_RANK, dueOf, stepById, stepOf, type MetCheck, type Step, type StepId } from './steps';
import { comparator, type SortBy } from './sorting';

export type GroupBy = 'plan' | 'due' | 'question';

export const GROUP_TABS: { id: GroupBy; title: string }[] = [
  { id: 'plan', title: 'Work plan' },
  { id: 'due', title: 'Due' },
  { id: 'question', title: 'Questions' },
];

/** True for a tab id this version of the app knows (an old preference may hold a tab that was dropped). */
export const isGroupBy = (id: unknown): id is GroupBy => GROUP_TABS.some((t) => t.id === id);

/** Whether an item appears in a tab at all: the questions tab lists only items with an open question. */
export const inTab = (it: WorkItem, by: GroupBy): boolean => by !== 'question' || it.open_questions.length > 0;

/** The sort a tab really uses: Due is a list by deadline, so it always sorts by due time (I26). */
export const sortFor = (by: GroupBy, sort: SortBy): SortBy => (by === 'due' ? 'due' : sort);

export interface Group {
  id: string;
  title: string;
  hint?: string;
  items: WorkItem[];
}

/** The district as the pipeline names it (aliases merged, P13). */
export const districtOf = (it: WorkItem): string => it.district || 'Unknown';

/** The group of items Lena put on hold: last in every tab, collapsed (10.2). */
export const ON_HOLD_GROUP = 'on_hold';

/** The group keys an item belongs to. */
function keysOf(it: WorkItem, by: GroupBy, clock: Clock, isMet?: MetCheck): string[] {
  switch (by) {
    case 'plan':
      return [stepOf(it, clock, isMet)];
    case 'due':
      return [dueBucket(dueOf(it), clock)];
    case 'question':
      return [...new Set(it.open_questions.map((q) => q.id))];
  }
}

/** The title of a group. */
function titleOf(by: GroupBy, id: string, plan: Step[], clock: Clock, questionLabels: Record<string, string>): string {
  if (id === ON_HOLD_GROUP) return 'On hold';
  switch (by) {
    case 'plan': {
      const s = stepById(plan, id as StepId);
      return `${s.n} ${s.title}`;
    }
    case 'due':
      return dueBuckets(clock.dueNowWindow).find((b) => b.id === id)?.title ?? id;
    case 'question':
      return questionLabels[id] ?? id;
  }
}

/** Group and sort the items for one tab. Items that don't belong to the tab (inTab) are left out. */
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
    if (!inTab(it, by)) continue;
    const pulled = stepOf(it, clock, opts.isMet) === 'today';
    const keys = opts.onHold?.(it) && !pulled ? [ON_HOLD_GROUP] : keysOf(it, by, clock, opts.isMet);
    for (const k of keys) {
      const list = buckets.get(k) ?? [];
      list.push(it);
      buckets.set(k, list);
    }
  }
  const cmp = comparator(sortFor(by, sort), clock, opts.isDone, opts.isMet);
  const groups: Group[] = [...buckets].map(([id, list]) => ({
    id,
    title: titleOf(by, id, plan, clock, opts.questionLabels ?? {}),
    items: list.sort(cmp),
  }));
  const order: (g: Group) => number =
    by === 'plan'
      ? (g) => STEP_RANK.get(g.id as StepId) ?? 99
      : by === 'due'
        ? (g) => DUE_BUCKET_RANK[g.id as keyof typeof DUE_BUCKET_RANK]
        : (g) => -g.items.length; // questions: the most asked first
  const last = (g: Group) => (g.id === ON_HOLD_GROUP ? 1 : 0);
  return groups.sort((a, b) => last(a) - last(b) || order(a) - order(b) || a.title.localeCompare(b.title));
}
