/**
 * Deadline alerts (D-13): what the deadline bar under the top bar shows on every pane. Nothing due may go
 * unnoticed: every open deadline that is overdue or due within the due-now window, hard deadlines first.
 */
import type { WorkItem } from './types';
import { endOfDay, toMin, type Clock, type Minutes } from './time';

export interface DeadlineAlert {
  itemId: string;
  title: string;
  due: Minutes;
  level: 'overdue' | 'soon';
  hard: boolean;
}

/** Open deadlines that are overdue or due within the window, hard deadlines first, then by time. */
export function deadlineAlerts(items: WorkItem[], clock: Clock, isMet: (itemId: string, kind: string) => boolean): DeadlineAlert[] {
  const out: DeadlineAlert[] = [];
  for (const it of items)
    for (const d of it.deadlines) {
      if (isMet(it.id, d.kind)) continue;
      const due = toMin(d.due_at);
      if (due - clock.now > clock.dueNowWindow) continue;
      out.push({ itemId: it.id, title: d.title, due, level: due < clock.now ? 'overdue' : 'soon', hard: d.hard });
    }
  return out.sort((a, b) => Number(b.hard) - Number(a.hard) || a.due - b.due);
}

/** The next hard deadline that is still open (the deadline bar names it), or null. */
export function nextHardDeadline(
  items: WorkItem[],
  clock: Clock,
  isMet: (itemId: string, kind: string) => boolean,
): { itemId: string; title: string; kind: string; due: Minutes } | null {
  let best: { itemId: string; title: string; kind: string; due: Minutes } | null = null;
  for (const it of items)
    for (const d of it.deadlines) {
      if (!d.hard || isMet(it.id, d.kind)) continue;
      const due = toMin(d.due_at);
      if (due < clock.now) continue;
      if (!best || due < best.due) best = { itemId: it.id, title: d.title, kind: d.kind, due };
    }
  return best;
}

/** Hard deadlines due on the simulated day (open or not), in time order: the KPI tile "Hard deadlines today". */
export function hardDeadlinesToday(items: WorkItem[], clock: Clock) {
  const end = endOfDay(clock.now);
  return items
    .flatMap((it) => it.deadlines.filter((d) => d.hard).map((d) => ({ itemId: it.id, deadline: d, due: toMin(d.due_at) })))
    .filter((x) => x.due < end && x.due >= end - 1440)
    .sort((a, b) => a.due - b.due);
}
