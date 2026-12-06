// Lena's actions (simulated, decision E1) and the one number (decision C3).
import type { WorkItem } from './types';
import { toMin, type Minutes } from './time';

export type UserActionType =
  | 'send_reply'      // a customer reply was approved and "sent"; payload.flags = live check at that moment
  | 'log_call'        // Lena called the customer; a call is a reply under R7
  | 'send_internal'   // handover to Personenschaden team, approval request to team lead, Reparaturfreigabe
  | 'approve_answer'  // an answer-once block was approved for a question type
  | 'merge' | 'link_policy' | 'fix_plate' | 'link_message' | 'discard_draft'
  | 'mark_done' | 'reopen';

export interface UserAction {
  id: string;
  at: Minutes;        // simulated clock at the moment of the action
  type: UserActionType;
  itemId?: string;
  payload?: { text?: string; channel?: string; batchId?: string; intent?: string; blockFlags?: string[]; openSlots?: number };
}

/** A first reply counts when it was sent without block flags and without open [[LENA]] slots, or when Lena called. */
export function isCompliantFirstReply(a: UserAction): boolean {
  if (a.type === 'log_call') return true;
  if (a.type !== 'send_reply') return false;
  return (a.payload?.blockFlags?.length ?? 0) === 0 && (a.payload?.openSlots ?? 0) === 0;
}

export function replySlaDue(it: WorkItem): Minutes | null {
  const d = it.deadlines.find((x) => x.kind === 'reply_sla');
  return d ? toMin(d.due_at) : null;
}

export interface HeroMetric {
  total: number;          // storm damage events (duplicates count once)
  inTime: number;         // compliant first reply at or before the R7 due time
  late: number;           // compliant first reply, but after the due time
  missed: number;         // due time passed, no compliant first reply yet
  open: number;           // not due yet, no compliant first reply yet
  share: number;          // inTime / total
  nextDue: Minutes | null;
  dueToday: number;       // open items that fall due before midnight of the simulated day
}

export function heroMetric(items: WorkItem[], log: UserAction[], now: Minutes): HeroMetric {
  const firstReply = new Map<string, Minutes>();
  for (const a of log) {
    if (!a.itemId || !isCompliantFirstReply(a)) continue;
    const prev = firstReply.get(a.itemId);
    if (prev === undefined || a.at < prev) firstReply.set(a.itemId, a.at);
  }
  const endOfDay = (Math.floor(now / 1440) + 1) * 1440;
  const m: HeroMetric = { total: 0, inTime: 0, late: 0, missed: 0, open: 0, share: 0, nextDue: null, dueToday: 0 };
  for (const it of items) {
    if (!it.storm) continue;
    const due = replySlaDue(it);
    if (due === null) continue;
    m.total++;
    const sent = firstReply.get(it.id);
    if (sent !== undefined) {
      if (sent <= due) m.inTime++;
      else m.late++;
    } else if (due < now) {
      m.missed++;
    } else {
      m.open++;
      if (m.nextDue === null || due < m.nextDue) m.nextDue = due;
      if (due < endOfDay) m.dueToday++;
    }
  }
  m.share = m.total ? m.inTime / m.total : 0;
  return m;
}

/** Day progress (chart g): items Lena has finished. */
export function doneItemIds(log: UserAction[]): Set<string> {
  const done = new Set<string>();
  for (const a of [...log].sort((x, y) => x.at - y.at)) {
    if (!a.itemId) continue;
    if (a.type === 'send_reply' || a.type === 'mark_done') done.add(a.itemId);
    if (a.type === 'reopen') done.delete(a.itemId);
  }
  return done;
}
