// The work plan (order in which Lena works), urgency sorting and the grouping tabs.
import type { ApprovalMode, Lane, ReplyChannel, SubLane, WorkItem } from './types';
import { DUE_BUCKETS, DUE_BUCKET_RANK, dueBucket, toMin, type Minutes } from './time';

export type StepId =
  | 'today' | 'safety' | 'overdue' | 'batch'
  | 'confirm_link' | 'questions' | 'not_covered' | 'call' | 'lawyer'
  | 'follow_up' | 'no_action';

export interface Step {
  id: StepId;
  n: string;            // shown as "1", "2", …, "5a": the plan is a real sequence
  lane: Lane;
  subLane?: SubLane;
  title: string;
  why: string;          // why this step sits here (shown in the plan and on hover)
  how: string;          // how Lena clears it
  mode: ApprovalMode | 'call' | 'answer' | 'none';
}

/** Order = consequence of delay first, then customers served per minute (decision D-2). */
export const WORK_PLAN: Step[] = [
  { id: 'today', n: '1', lane: 'today', title: 'Due now', mode: 'check_and_send',
    why: 'Hard deadlines of the day (repair slot, 24-hour injury handover, rental limit) and every item whose deadline falls within the next 2 hours or has passed today (D-12, D-14).',
    how: 'Check and send the prepared messages: internal handover first, then the customer.' },
  { id: 'safety', n: '2', lane: 'safety', title: 'Do-not-drive messages', mode: 'check_and_send',
    why: 'Broken glass or water inside: the car must not be driven (R5), whatever else is open (I13). Customers may drive to work this morning.',
    how: 'One glance per simple message, then send; where something else is open, fill it in or call. Each offers Klarsicht Autoglas.' },
  { id: 'overdue', n: '3', lane: 'overdue', title: 'Customers waiting too long', mode: 'fill_in',
    why: 'Already past the one-working-day reply rule (R7). Most answered weeks ago via the noreply address.',
    how: 'Fill in the next step, then send.' },
  { id: 'batch', n: '4', lane: 'batch', title: 'Ready for batch approval', mode: 'batch',
    why: 'Every check passes and nothing needs a decision. A few minutes secure many first replies.',
    how: 'Read a few samples, then approve all.' },
  { id: 'confirm_link', n: '5a', lane: 'review', subLane: 'confirm_link', title: 'Confirm the policy link', mode: 'fill_in',
    why: 'Standard reply, but the policy was found by one identifier only (medium confidence). The reply names car and plate, so a wrong link would show a customer someone else\'s data (D-11).',
    how: 'Check the evidence, confirm the link, then send.' },
  { id: 'questions', n: '5b', lane: 'review', subLane: 'questions', title: 'Open questions and decisions', mode: 'answer',
    why: "Questions the handbook doesn't answer, and broken mirrors or lights where Lena decides whether R5 applies (I16). The same few questions repeat across customers.",
    how: 'Answer each question type once, then check and send each reply.' },
  { id: 'not_covered', n: '5c', lane: 'review', subLane: 'not_covered', title: 'Not covered', mode: 'fill_in',
    why: 'Haftpflicht only: hail damage to the own car is not paid. Telling a customer this always needs a human.',
    how: 'Check each reply, then send.' },
  { id: 'call', n: '5d', lane: 'review', subLane: 'call', title: 'Calls', mode: 'call',
    why: 'The customer asked for a call or said they cannot use the app.',
    how: 'Call, log the call, send a short written summary.' },
  { id: 'lawyer', n: '5e', lane: 'review', subLane: 'lawyer', title: 'Lawyer letters', mode: 'fill_in',
    why: "Anspruchsschreiben with a 14-day deadline. The claimant isn't the driver the customer named.",
    how: 'Check the claimant, then answer before the deadline.' },
  { id: 'follow_up', n: '6', lane: 'follow_up', title: 'Follow-up', mode: 'fill_in',
    why: 'Promised payouts, app messages nobody opened, no news from a third party for 14 days, an invoice unpaid for 7 days, a customer silent for 7 days (I17; days in config.yaml).',
    how: 'Check and nudge.' },
  { id: 'no_action', n: '7', lane: 'no_action', title: 'Nothing to do today', mode: 'none',
    why: 'Waiting on third parties, or the customer only said thank you.',
    how: 'Close where possible.' },
];

const STEP_RANK = new Map(WORK_PLAN.map((s, i) => [s.id, i]));

/** Review sub-lane. The pipeline sets `sub_lane` (P3); this fallback uses the same precedence. */
export function subLaneOf(it: WorkItem): SubLane | undefined {
  if (it.lane !== 'review') return undefined;
  if (it.sub_lane) return it.sub_lane;
  if (it.deadlines.some((d) => d.kind === 'lawyer_response')) return 'lawyer';
  if (!it.coverage_check.covers_event) return 'not_covered';
  if (it.signals.callback_requested || it.signals.vulnerable) return 'call';
  return 'questions';
}

/** D-11: a link found by one identifier only must be confirmed by Lena before any reply goes out. */
export function hasUnconfirmedLink(it: WorkItem): boolean {
  return Object.values(it.policy_matches).some((m) => m.method === 'matched' && m.confidence !== 'high');
}

const endOfDay = (now: Minutes): Minutes => (Math.floor(now / 1440) + 1) * 1440;

/** D-12: a hard deadline that falls due on the (simulated) day pulls its item into step 1, whatever its lane. */
export function hasHardDeadlineToday(it: WorkItem, now: Minutes): boolean {
  return it.deadlines.some((d) => d.hard && toMin(d.due_at) < endOfDay(now));
}

/** D-14: any deadline that falls due within the next 2 hours, or passed earlier today, pulls its item into step 1. */
export const DUE_NOW_WINDOW = 120;
export function isDueNow(it: WorkItem, now: Minutes): boolean {
  const startOfDay = Math.floor(now / 1440) * 1440;
  return it.deadlines.some((d) => {
    const due = toMin(d.due_at);
    return due >= startOfDay && due <= now + DUE_NOW_WINDOW;
  });
}

export function stepOf(it: WorkItem, now?: Minutes): StepId {
  if (now !== undefined && (hasHardDeadlineToday(it, now) || isDueNow(it, now))) return 'today';
  // Until P10 lands in the pipeline, batch items with a medium link are moved here.
  if (it.lane === 'batch' && hasUnconfirmedLink(it)) return 'confirm_link';
  return it.lane === 'review' ? (subLaneOf(it) as StepId) : (it.lane as StepId);
}

export function stepById(id: StepId): Step {
  const s = WORK_PLAN.find((x) => x.id === id);
  if (!s) throw new Error(`Unknown step ${id}`);
  return s;
}

/** The deadline the item is sorted by. */
export function dueOf(it: WorkItem): Minutes | null {
  return it.next_due ? toMin(it.next_due.due_at) : null;
}

// ---------------------------------------------------------------------------------------------
// Sorting (decision D3). Default "urgency"; Lena can switch. Grouping and sorting are independent.
// ---------------------------------------------------------------------------------------------

export type SortBy = 'urgency' | 'due' | 'received' | 'attention';

export const SORTS: { id: SortBy; title: string; explain: string }[] = [
  { id: 'urgency', title: 'Urgency',
    explain: 'Work-plan step, then overdue before due, then attention (vulnerable, frustrated, needs the car), then due time, then oldest first.' },
  { id: 'due', title: 'Due time', explain: 'Earliest deadline first; items without a deadline last.' },
  { id: 'received', title: 'Received', explain: 'Oldest claim first (first come, first served).' },
  { id: 'attention', title: 'Attention', explain: 'Highest attention score first, then urgency.' },
];

type Key = (number | string)[];

function urgencyKey(it: WorkItem, now: Minutes): Key {
  const step = STEP_RANK.get(stepOf(it, now)) ?? 99;
  const due = dueOf(it);
  const dueMin = due ?? Number.MAX_SAFE_INTEGER;
  if (it.lane === 'today') {   // step 1 strictly by the clock of its hard deadline
    const hard = it.next_hard_due ? toMin(it.next_hard_due.due_at) : dueMin;
    return [step, hard, 0, 0, it.opened_at];
  }
  if (it.lane === 'safety') {  // do-not-drive first: the simple ones before those with more open (review point 1)
    const more = it.reasons.some((r) => r.startsWith('Also open:')) ? 1 : 0;
    return [step, more, DUE_BUCKET_RANK[dueBucket(due, now)], -it.attention, dueMin, it.opened_at];
  }
  return [step, DUE_BUCKET_RANK[dueBucket(due, now)], -it.attention, dueMin, it.opened_at];
}

function compareKeys(a: Key, b: Key): number {
  for (let i = 0; i < a.length; i++) {
    const x = a[i]!;
    const y = b[i]!;
    if (x < y) return -1;
    if (x > y) return 1;
  }
  return 0;
}

export function comparator(sort: SortBy, now: Minutes, isDone: (id: string) => boolean = () => false) {
  return (a: WorkItem, b: WorkItem): number => {
    const done = Number(isDone(a.id)) - Number(isDone(b.id)); // done items sink to the bottom
    if (done !== 0) return done;
    const ua = urgencyKey(a, now);
    const ub = urgencyKey(b, now);
    switch (sort) {
      case 'urgency':
        return compareKeys(ua, ub);
      case 'due':
        return compareKeys([dueOf(a) ?? Number.MAX_SAFE_INTEGER, ...ua], [dueOf(b) ?? Number.MAX_SAFE_INTEGER, ...ub]);
      case 'received':
        return compareKeys([a.opened_at, a.id], [b.opened_at, b.id]);
      case 'attention':
        return compareKeys([-a.attention, ...ua], [-b.attention, ...ub]);
    }
  };
}

// ---------------------------------------------------------------------------------------------
// Grouping tabs (decision D2)
// ---------------------------------------------------------------------------------------------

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
  app: 'Kumulus app', email: 'Email', whatsapp: 'WhatsApp', sms: 'SMS (voice claims)',
};

/** The district as the pipeline names it (aliases merged, P13). */
export const districtOf = (it: WorkItem): string => it.district || 'Unknown';

/** Keys an item belongs to. Only the question tab allows several groups per item. */
function keysOf(it: WorkItem, by: GroupBy, now: Minutes): string[] {
  switch (by) {
    case 'plan': return [stepOf(it, now)];
    case 'due': return [dueBucket(dueOf(it), now)];
    case 'question': return it.open_questions.length ? [...new Set(it.open_questions.map((q) => q.id))] : ['none'];
    case 'channel': return [it.reply_channel];
    case 'coverage': return [it.coverage_check.coverage];
    case 'location': return [districtOf(it)];
  }
}

export function groupItems(
  items: WorkItem[], by: GroupBy, sort: SortBy, now: Minutes,
  opts: { questionLabels?: Record<string, string>; isDone?: (id: string) => boolean } = {},
): Group[] {
  const buckets = new Map<string, WorkItem[]>();
  for (const it of items) for (const k of keysOf(it, by, now)) {
    const list = buckets.get(k) ?? [];
    list.push(it);
    buckets.set(k, list);
  }
  const cmp = comparator(sort, now, opts.isDone);
  const groups: Group[] = [...buckets].map(([id, list]) => ({ id, title: titleOf(by, id, opts.questionLabels), items: list.sort(cmp) }));

  const order: (g: Group) => number =
    by === 'plan' ? (g) => STEP_RANK.get(g.id as StepId) ?? 99
    : by === 'due' ? (g) => DUE_BUCKET_RANK[g.id as keyof typeof DUE_BUCKET_RANK]
    : by === 'coverage' ? (g) => ['Teilkasko', 'Vollkasko', 'Haftpflicht'].indexOf(g.id)
    : by === 'question' ? (g) => (g.id === 'none' ? Number.MAX_SAFE_INTEGER : -g.items.length)
    : (g) => -g.items.length; // channel, location: biggest group first
  return groups.sort((a, b) => order(a) - order(b) || a.title.localeCompare(b.title));
}

function titleOf(by: GroupBy, id: string, questionLabels: Record<string, string> = {}): string {
  switch (by) {
    case 'plan': { const s = stepById(id as StepId); return `${s.n} ${s.title}`; }
    case 'due': return DUE_BUCKETS.find((b) => b.id === id)?.title ?? id;
    case 'question': return id === 'none' ? 'No open question' : questionLabels[id] ?? id;
    case 'channel': return CHANNEL_TITLES[id as ReplyChannel] ?? id;
    case 'coverage': return id === 'Haftpflicht' ? 'Haftpflicht (own car not covered)' : id;
    case 'location': return id;
  }
}

// ---------------------------------------------------------------------------------------------
// Deadline alerts (D-13): the bar under the top bar. Nothing due may go unnoticed.
// ---------------------------------------------------------------------------------------------

export interface DeadlineAlert { itemId: string; title: string; due: Minutes; level: 'overdue' | 'soon'; hard: boolean }

/** Open deadlines that are overdue or due within `withinMin` minutes, hard deadlines first. */
export function deadlineAlerts(items: WorkItem[], now: Minutes, isDone: (id: string) => boolean, withinMin = 120): DeadlineAlert[] {
  const out: DeadlineAlert[] = [];
  for (const it of items) {
    if (isDone(it.id)) continue;
    for (const d of it.deadlines) {
      const due = toMin(d.due_at);
      if (due - now > withinMin) continue;
      out.push({ itemId: it.id, title: d.title, due, level: due < now ? 'overdue' : 'soon', hard: d.hard });
    }
  }
  return out.sort((a, b) => Number(b.hard) - Number(a.hard) || a.due - b.due);
}
