/**
 * The grouping tabs of the Claims list (SPEC 10.1, decision D2): work plan, due, question, channel, coverage,
 * location. Only the question tab lets an item sit in several groups.
 */
import type { ReplyChannel, WorkItem } from './types';
import { DUE_BUCKET_RANK, dueBucket, dueBuckets, type Clock } from './time';
import { STEP_RANK, dueOf, stepById, stepOf, type MetCheck, type Step, type StepId } from './steps';
import { comparator, type SortBy } from './sorting';

export type GroupBy = 'plan' | 'due' | 'question' | 'channel' | 'coverage' | 'location';

export const GROUP_TABS: { id: GroupBy; title: string }[] = [
  { id: 'plan', title: 'Work plan' },
  { id: 'due', title: 'Due' },
  { id: 'question', title: 'Question' },
  { id: 'channel', title: 'Channel' },
  { id: 'coverage', title: 'Coverage' },
  { id: 'location', title: 'Location' },
];

export interface Group {
  id: string;
  title: string;
  hint?: string;
  items: WorkItem[];
}

const CHANNEL_TITLES: Record<ReplyChannel, string> = {
  app: 'Kumulus app',
  email: 'Email',
  whatsapp: 'WhatsApp',
  sms: 'SMS (voice claims)',
};

/** Coverage groups in their order; Haftpflicht last, because it is the "not covered" group. */
const COVERAGE_ORDER = ['Teilkasko', 'Vollkasko', 'Haftpflicht'];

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
      return it.open_questions.length ? [...new Set(it.open_questions.map((q) => q.id))] : ['none'];
    case 'channel':
      return [it.reply_channel];
    case 'coverage':
      return [it.coverage_check.coverage];
    case 'location':
      return [districtOf(it)];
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
      return id === 'none' ? 'No open question' : (questionLabels[id] ?? id);
    case 'channel':
      return CHANNEL_TITLES[id as ReplyChannel] ?? id;
    case 'coverage':
      return id === 'Haftpflicht' ? 'Haftpflicht (own car not covered)' : id;
    case 'location':
      return id;
  }
}

/** Group and sort the items for one tab. */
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
    title: titleOf(by, id, plan, clock, opts.questionLabels ?? {}),
    items: list.sort(cmp),
  }));
  const order: (g: Group) => number =
    by === 'plan'
      ? (g) => STEP_RANK.get(g.id as StepId) ?? 99
      : by === 'due'
        ? (g) => DUE_BUCKET_RANK[g.id as keyof typeof DUE_BUCKET_RANK]
        : by === 'coverage'
          ? (g) => COVERAGE_ORDER.indexOf(g.id)
          : by === 'question'
            ? (g) => (g.id === 'none' ? Number.MAX_SAFE_INTEGER : -g.items.length)
            : (g) => -g.items.length; // channel, location: biggest group first
  const last = (g: Group) => (g.id === ON_HOLD_GROUP ? 1 : 0);
  return groups.sort((a, b) => last(a) - last(b) || order(a) - order(b) || a.title.localeCompare(b.title));
}
