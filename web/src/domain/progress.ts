/**
 * How far Lena is (SPEC 14.5, I6): which deadlines her work met, the work status of each item, and "done today".
 *
 * The same rules as the pipeline's read-back (P18), from the same place: a reply to the customer or a logged call
 * meets R7; a handover or a message to someone else meets the deadline it names only where rules.json
 * `workspace.deadline_met_by` allows that action to that party. Only work done by the clock's time counts.
 */
import type { WorkItem, WorkspaceRules } from './types';
import { endOfDay, toMin, type Clock } from './time';
import type { ItemStateName, WorkspaceView } from './workspace';
import type { StepId } from './steps';

/** True if rules.json lets this kind of action (handover or message), to this party, meet this deadline kind. */
export function canMeet(rules: WorkspaceRules, kind: string, how: 'handover' | 'message', party: string): boolean {
  const allowed = rules.deadline_met_by[kind]?.[how];
  return allowed !== undefined && (allowed === 'any' || allowed === party);
}

/** When Lena's work met a deadline of an item (wall-clock minutes), or null while it is open. */
export type MetAt = (itemId: string, kind: string) => number | null;
/** Whether a deadline of an item is met at the clock's time. */
export type IsMet = (itemId: string, kind: string) => boolean;

/** The time each deadline was met by Lena's work done by the clock's time (the earliest action counts). */
export function deadlineMetTimes(ws: WorkspaceView, rules: WorkspaceRules, clock: Clock): MetAt {
  const met = new Map<string, number>();
  const key = (itemId: string, kind: string) => `${itemId}\u0000${kind}`;
  const record = (itemId: string, kind: string, at: number) => {
    const k = key(itemId, kind);
    const prev = met.get(k);
    if (prev === undefined || at < prev) met.set(k, at);
  };
  for (const m of ws.messages) {
    if (m.at > clock.now) continue;
    if (m.toParty === 'customer') record(m.itemId, 'reply_sla', m.at);
    if (m.answersDeadline && canMeet(rules, m.answersDeadline, 'message', m.toParty)) record(m.itemId, m.answersDeadline, m.at);
  }
  for (const h of ws.handovers) {
    if (h.at > clock.now) continue;
    if (h.answersDeadline && canMeet(rules, h.answersDeadline, 'handover', h.toTeam)) record(h.itemId, h.answersDeadline, h.at);
  }
  return (itemId, kind) => met.get(key(itemId, kind)) ?? null;
}

/** A lookup "is this deadline of this item met by Lena's work at the clock's time?". */
export function deadlinesMet(ws: WorkspaceView, rules: WorkspaceRules, clock: Clock): IsMet {
  const metAt = deadlineMetTimes(ws, rules, clock);
  return (itemId, kind) => metAt(itemId, kind) !== null;
}

/** The earliest deadline of the item that is still open at the clock's time (I14), or null. */
export function nextOpenDue(it: WorkItem, isMet: IsMet): number | null {
  let best: number | null = null;
  for (const d of it.deadlines) {
    if (isMet(it.id, d.kind)) continue;
    const due = toMin(d.due_at);
    if (best === null || due < best) best = due;
  }
  return best;
}

/** The work status of an item: exactly one of open, handled, handed over, on hold, closed (14.5). */
export function workStatus(it: WorkItem, ws: WorkspaceView, clock: Clock, isMet: IsMet): ItemStateName {
  const st = ws.states.get(it.id);
  if (st && st.at <= clock.now) {
    if (st.state === 'closed') return 'closed';
    if (st.state === 'on_hold' && st.holdUntil !== null && st.holdUntil > clock.now) return 'on_hold';
  }
  const replied = ws.messages.some((m) => m.itemId === it.id && m.toParty === 'customer' && m.at <= clock.now);
  if (replied) return 'handled';
  const handedOver = ws.handovers.some((h) => h.itemId === it.id && h.at <= clock.now);
  const end = endOfDay(clock.now);
  const dueToday = it.deadlines.some((d) => !isMet(it.id, d.kind) && toMin(d.due_at) < end);
  if (handedOver && !dueToday) return 'handed_over';
  return 'open';
}

/** True if the step the item needs today is recorded (14.5): its status is anything but open, or it was checked. */
export function isDoneToday(
  it: WorkItem,
  step: StepId,
  ws: WorkspaceView,
  clock: Clock,
  isMet: IsMet,
): boolean {
  const status = workStatus(it, ws, clock, isMet);
  if (status === 'closed' || status === 'on_hold') return true;
  const st = ws.states.get(it.id);
  if (step === 'no_action') return st?.state === 'handled' && st.at <= clock.now; // "Checked, nothing to do"
  if (step === 'today') {
    // Every hard deadline due today met, and the customer reply it needs sent (or a call logged).
    const end = endOfDay(clock.now);
    const hardOpen = it.deadlines.some((d) => d.hard && toMin(d.due_at) < end && !isMet(it.id, d.kind));
    const replyOpen = it.deadlines.some((d) => d.kind === 'reply_sla' && !isMet(it.id, d.kind));
    return !hardOpen && !replyOpen;
  }
  if (step === 'lawyer') return it.deadlines.every((d) => d.kind !== 'lawyer_response' || isMet(it.id, d.kind));
  return status === 'handled' || status === 'handed_over';
}
