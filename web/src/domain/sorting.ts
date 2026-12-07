/**
 * Sorting the work items (SPEC 10.3, decision D3). The default is "urgency"; Lena can switch to due time,
 * received or attention. Grouping and sorting are independent; done items always sink to the bottom.
 */
import type { WorkItem } from './types';
import { DUE_BUCKET_RANK, dueBucket, type Clock } from './time';
import { STEP_RANK, dueOf, stepOf, type MetCheck } from './steps';

export type SortBy = 'urgency' | 'due' | 'received' | 'attention';

export const SORTS: { id: SortBy; title: string; explain: string }[] = [
  {
    id: 'urgency',
    title: 'Urgency',
    explain:
      'Work-plan step. In step 1 by the Due column, overdue first; in the other steps overdue before due, then attention (vulnerable, frustrated, needs the car), then due time, then oldest first.',
  },
  { id: 'due', title: 'Due time', explain: 'Earliest deadline first; items without a deadline last.' },
  { id: 'received', title: 'Received', explain: 'Oldest claim first (first come, first served).' },
  { id: 'attention', title: 'Attention', explain: 'Highest attention score first, then urgency.' },
];

type Key = (number | string)[];

/** The urgency key of an item: step, then the step's own order, then due bucket, attention and due time. */
function urgencyKey(it: WorkItem, clock: Clock, isMet?: MetCheck): Key {
  const stepId = stepOf(it, clock, isMet);
  const step = STEP_RANK.get(stepId) ?? 99;
  // The due time the Due column shows: the earliest deadline Lena hasn't met.
  const due = dueOf(it, isMet);
  const dueMin = due ?? Number.MAX_SAFE_INTEGER;
  if (stepId === 'today') {
    // Step 1 by the Due column, whatever pulled the item in: the earliest open deadline first, so an overdue one
    // leads (I33; it used to sort by the hard deadline while the column showed another one).
    return [step, dueMin, it.opened_at];
  }
  if (it.lane === 'safety') {
    // Do-not-drive first: the simple ones before those with more open (review point 1).
    const more = it.reasons.some((r) => r.startsWith('Also open:')) ? 1 : 0;
    return [step, more, DUE_BUCKET_RANK[dueBucket(due, clock)], -it.attention, dueMin, it.opened_at];
  }
  return [step, DUE_BUCKET_RANK[dueBucket(due, clock)], -it.attention, dueMin, it.opened_at];
}

/** Compare two keys element by element. */
function compareKeys(a: Key, b: Key): number {
  for (let i = 0; i < a.length; i++) {
    const x = a[i]!;
    const y = b[i]!;
    if (x < y) return -1;
    if (x > y) return 1;
  }
  return 0;
}

/** A comparator for Array.sort: done items last, then the chosen order. */
export function comparator(sort: SortBy, clock: Clock, isDone: (id: string) => boolean = () => false, isMet?: MetCheck) {
  return (a: WorkItem, b: WorkItem): number => {
    const done = Number(isDone(a.id)) - Number(isDone(b.id));
    if (done !== 0) return done;
    const ua = urgencyKey(a, clock, isMet);
    const ub = urgencyKey(b, clock, isMet);
    switch (sort) {
      case 'urgency':
        return compareKeys(ua, ub);
      case 'due':
        return compareKeys([dueOf(a, isMet) ?? Number.MAX_SAFE_INTEGER, ...ua], [dueOf(b, isMet) ?? Number.MAX_SAFE_INTEGER, ...ub]);
      case 'received':
        return compareKeys([a.opened_at, a.id], [b.opened_at, b.id]);
      case 'attention':
        return compareKeys([-a.attention, ...ua], [-b.attention, ...ub]);
    }
  };
}
