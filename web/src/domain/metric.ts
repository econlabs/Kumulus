/**
 * The one number (SPEC 13, decision C3): the share of storm damage events whose first response was
 * rule-compliant and arrived in time.
 *
 * - Rule-compliant: a reply to the customer sent without any block flag and without an open [[LENA]] slot at the
 *   moment of sending, or a logged call (R7 says "reply", and a call is a reply, D-9).
 * - In time: at or before the item's R7 due time.
 * Internal messages don't count; neither does a message to anyone but the customer.
 */
import type { WorkItem } from './types';
import { endOfDay, toMin, type Clock, type Minutes } from './time';
import type { SentMessage, WorkspaceView } from './workspace';

/** True if this message is a rule-compliant reply to the customer. */
export function isCompliantReply(m: SentMessage): boolean {
  if (m.toParty !== 'customer') return false;
  if (m.channel === 'call') return true;
  return m.blockFlags.length === 0 && m.openSlots === 0;
}

/** The R7 due time of an item (its first-reply deadline), or null. */
export function replySlaDue(it: WorkItem): Minutes | null {
  const d = it.deadlines.find((x) => x.kind === 'reply_sla');
  return d ? toMin(d.due_at) : null;
}

export interface HeroMetric {
  /** Storm damage events with an R7 deadline (duplicates count once). */
  total: number;
  /** Compliant first reply at or before the R7 due time. */
  inTime: number;
  /** Compliant first reply, but after the due time. */
  late: number;
  /** Due time passed, no compliant first reply yet. */
  missed: number;
  /** Not due yet, no compliant first reply yet. */
  open: number;
  /** inTime / total. */
  share: number;
  /** The earliest due time among the open ones. */
  nextDue: Minutes | null;
  /** Open items that fall due before midnight of the simulated day. */
  dueToday: number;
}

/** The first compliant reply per item (made by the clock's time; later ones don't exist yet). */
export function firstReplies(ws: WorkspaceView, now: Minutes): Map<string, Minutes> {
  const first = new Map<string, Minutes>();
  for (const m of ws.messages) {
    if (m.at > now || !isCompliantReply(m)) continue;
    const prev = first.get(m.itemId);
    if (prev === undefined || m.at < prev) first.set(m.itemId, m.at);
  }
  return first;
}

/** The one number at the clock's time. */
export function heroMetric(items: WorkItem[], ws: WorkspaceView, clock: Clock): HeroMetric {
  const first = firstReplies(ws, clock.now);
  const end = endOfDay(clock.now);
  const m: HeroMetric = { total: 0, inTime: 0, late: 0, missed: 0, open: 0, share: 0, nextDue: null, dueToday: 0 };
  for (const it of items) {
    if (!it.storm) continue;
    const due = replySlaDue(it);
    if (due === null) continue;
    m.total++;
    const sent = first.get(it.id);
    if (sent !== undefined) {
      if (sent <= due) m.inTime++;
      else m.late++;
    } else if (due < clock.now) {
      m.missed++;
    } else {
      m.open++;
      if (m.nextDue === null || due < m.nextDue) m.nextDue = due;
      if (due < end) m.dueToday++;
    }
  }
  m.share = m.total ? m.inTime / m.total : 0;
  return m;
}
