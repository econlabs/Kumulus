/**
 * The work plan (SPEC section 3, D-2): the order in which Lena works through the day, and which step each work
 * item is in at the simulated time.
 *
 * The pipeline decides the lane and the review sub-step of every item (P2, P3, P10). The app only re-evaluates
 * what depends on the clock (D-12, D-14): a hard deadline due on the simulated day, or any deadline within the
 * due-now window, pulls an item into step 1 "Due now". Numbers in the step texts come from config.yaml.
 */
import type { ApprovalMode, Lane, SubLane, Thresholds, WorkItem } from './types';
import { endOfDay, formatWindow, startOfDay, toMin, type Clock } from './time';

export type StepId =
  | 'today'
  | 'safety'
  | 'overdue'
  | 'batch'
  | 'confirm_link'
  | 'questions'
  | 'not_covered'
  | 'call'
  | 'lawyer'
  | 'follow_up'
  | 'no_action';

export interface Step {
  id: StepId;
  /** Shown as "1", "2", …, "5a": the plan is a real sequence. */
  n: string;
  lane: Lane;
  subLane?: SubLane;
  title: string;
  /** Why this step sits here (shown in the plan and on hover). */
  why: string;
  /** How Lena clears it. */
  how: string;
  mode: ApprovalMode | 'call' | 'answer' | 'none';
}

/** The steps in their order (decision D-2): consequence of delay first, then customers served per minute. */
export const STEP_ORDER: StepId[] = [
  'today',
  'safety',
  'overdue',
  'batch',
  'confirm_link',
  'questions',
  'not_covered',
  'call',
  'lawyer',
  'follow_up',
  'no_action',
];

/** Position of each step in the plan, for sorting. */
export const STEP_RANK: ReadonlyMap<StepId, number> = new Map(STEP_ORDER.map((id, i) => [id, i]));

/** "a, b, c" with a capital first letter. */
const sentence = (parts: string[]): string => {
  const text = parts.join(', ');
  return text.charAt(0).toUpperCase() + text.slice(1);
};

/** The steps with their texts; numbers in the texts come from config.yaml (I12). */
export function workPlan(t: Thresholds): Step[] {
  const window = formatWindow(t.due_now_window_minutes);
  return [
    {
      id: 'today', n: '1', lane: 'today', title: 'Due now', mode: 'check_and_send',
      why: `Hard deadlines of the day (repair slot, 24-hour injury handover, rental limit) and every item whose deadline falls within the next ${window} or has passed today (D-12, D-14).`,
      how: 'Check and send the prepared messages: internal handover first, then the customer.',
    },
    {
      id: 'safety', n: '2', lane: 'safety', title: 'Do-not-drive messages', mode: 'check_and_send',
      why: 'Broken glass or water inside: the car must not be driven (R5), whatever else is open (I13). Customers may drive to work this morning.',
      how: 'One glance per simple message, then send; where something else is open, fill it in or call. Each offers Klarsicht Autoglas.',
    },
    {
      id: 'overdue', n: '3', lane: 'overdue', title: 'Customers waiting too long', mode: 'fill_in',
      why: t.late_payout_waits_too_long
        ? 'Already past the one-working-day reply rule (R7), most of them answered weeks ago via the noreply address, or a payout Lena promised is late (I32).'
        : 'Already past the one-working-day reply rule (R7). Most answered weeks ago via the noreply address.',
      how: 'Fill in the next step, then send.',
    },
    {
      id: 'batch', n: '4', lane: 'batch', title: 'Ready for batch approval', mode: 'batch',
      why: 'Every check passes and nothing needs a decision. A few minutes secure many first replies.',
      how: 'Read a few samples, then approve all.',
    },
    {
      id: 'confirm_link', n: '5a', lane: 'review', subLane: 'confirm_link', title: 'Confirm the policy link', mode: 'fill_in',
      why: "Standard reply, but the policy was found by one identifier only (medium confidence). The reply names car and plate, so a wrong link would show a customer someone else's data (D-11).",
      how: 'Check the evidence, confirm the link, then send.',
    },
    {
      id: 'questions', n: '5b', lane: 'review', subLane: 'questions', title: 'Open questions and decisions', mode: 'answer',
      why: "Questions the handbook doesn't answer, and broken mirrors or lights where Lena decides whether R5 applies (I16). The same few questions repeat across customers.",
      how: 'Answer each question type once, then check and send each reply.',
    },
    {
      id: 'not_covered', n: '5c', lane: 'review', subLane: 'not_covered', title: 'Not covered', mode: 'fill_in',
      why: 'Haftpflicht only: hail damage to the own car is not paid. Telling a customer this always needs a human.',
      how: 'Check each reply, then send.',
    },
    {
      id: 'call', n: '5d', lane: 'review', subLane: 'call', title: 'Calls', mode: 'call',
      why: 'The customer asked for a call or said they cannot use the app.',
      how: 'Call, log the call, send a short written summary.',
    },
    {
      id: 'lawyer', n: '5e', lane: 'review', subLane: 'lawyer', title: 'Lawyer letters', mode: 'fill_in',
      why: `Anspruchsschreiben with a deadline (${t.lawyer_deadline_days_default} days unless the letter names one). The claimant isn't the driver the customer named.`,
      how: 'Check the claimant, then answer before the deadline.',
    },
    {
      id: 'follow_up', n: '6', lane: 'follow_up', title: 'Follow-up', mode: 'fill_in',
      why: `${sentence([
        ...(t.late_payout_waits_too_long ? [] : ['promised payouts']),
        `app messages unopened for ${t.unread_app_message_days} days`,
        `no news from a third party for ${t.stale_days_waiting_on_third_party} days`,
        `an invoice unpaid for ${t.stale_days_invoice_unpaid} days`,
        `a customer silent for ${t.remind_customer_after_days} days`,
      ])} (I17).`,
      how: 'Check and nudge.',
    },
    {
      id: 'no_action', n: '7', lane: 'no_action', title: 'Nothing to do today', mode: 'none',
      why: 'Waiting on third parties, or the customer only said thank you.',
      how: 'Close where possible.',
    },
  ];
}

/** One step of the plan by id. */
export function stepById(plan: Step[], id: StepId): Step {
  const s = plan.find((x) => x.id === id);
  if (!s) throw new Error(`Unknown step ${id}`);
  return s;
}

/** Whether a deadline of an item is met by Lena's work (progress.ts); by default nothing is. */
export type MetCheck = (itemId: string, kind: string) => boolean;
const NOTHING_MET: MetCheck = () => false;

/** D-12: an open hard deadline that falls due on the (simulated) day pulls its item into step 1, whatever its lane. */
export function hasHardDeadlineToday(it: WorkItem, clock: Clock, isMet: MetCheck = NOTHING_MET): boolean {
  return it.deadlines.some((d) => d.hard && !isMet(it.id, d.kind) && toMin(d.due_at) < endOfDay(clock.now));
}

/** D-14: an open deadline that falls due within the due-now window, or passed earlier today, pulls its item into step 1. */
export function isDueNow(it: WorkItem, clock: Clock, isMet: MetCheck = NOTHING_MET): boolean {
  const dayStart = startOfDay(clock.now);
  return it.deadlines.some((d) => {
    if (isMet(it.id, d.kind)) return false;
    const due = toMin(d.due_at);
    return due >= dayStart && due <= clock.now + clock.dueNowWindow;
  });
}

/** The step the pipeline put the item in (lane, or the review sub-step it set, P3). */
export function plannedStep(it: WorkItem): StepId {
  if (it.lane === 'review') {
    if (!it.sub_lane) throw new Error(`Review item ${it.id} has no sub-step`);
    return it.sub_lane;
  }
  return it.lane;
}

/**
 * The step an item is in at the clock's time: the pipeline's step, unless an open deadline pulls it into step 1.
 * A deadline Lena already met pulls nothing.
 */
export function stepOf(it: WorkItem, clock?: Clock, isMet: MetCheck = NOTHING_MET): StepId {
  if (clock && (hasHardDeadlineToday(it, clock, isMet) || isDueNow(it, clock, isMet))) return 'today';
  return plannedStep(it);
}

/** D-11: the pipeline lists the claims whose policy link Lena must confirm before any reply goes out (P10). */
export const hasUnconfirmedLink = (it: WorkItem): boolean => it.unconfirmed_links.length > 0;

/**
 * The deadline the item is sorted by and the Due column shows: its earliest deadline Lena hasn't met (I14, I33).
 * Without a check of her work it is the pipeline's next deadline.
 */
export function dueOf(it: WorkItem, isMet: MetCheck = NOTHING_MET): number | null {
  let best: number | null = null;
  for (const d of it.deadlines) {
    if (isMet(it.id, d.kind)) continue;
    const due = toMin(d.due_at);
    if (best === null || due < best) best = due;
  }
  return best;
}
