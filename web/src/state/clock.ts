/**
 * The simulated clock (SPEC 14.3, C4, D-3): "now" is the snapshot plus an offset Lena sets.
 *
 * The clock doesn't tick by itself, so the walkthrough stays reproducible. It runs from the snapshot to the later
 * of the next working day's start and the snapshot plus 24 hours (I11), and it can't move back behind Lena's last
 * action (I18). Moving it recomputes due states, countdowns, sort order and the one number; it never changes the
 * action log. The offset is kept in workspace.db (app_session `clock_offset_min`).
 */
import { create } from 'zustand';
import { endOfDay, formatTime, startOfDay, toMin, type Clock, type Minutes } from '../domain/time';
import type { KumulusData, WorkItem } from '../domain/types';
import { replySlaDue } from '../domain/metric';
import { deadlineName } from '../copy/deadlines';

/** Minutes after the snapshot that the clock shows. */
interface ClockStore {
  offset: Minutes;
  setOffset(offset: Minutes): void;
}

export const useClockStore = create<ClockStore>((set) => ({
  offset: 0,
  setOffset: (offset) => set({ offset }),
}));

/** The slider's step (5 minutes, 14.3). */
export const CLOCK_STEP: Minutes = 5;

/** The start of the working day ("08:00") on the day of `min`. */
export function workdayStart(data: KumulusData, min: Minutes): Minutes {
  const [h, m] = data.meta.workday_start.split(':').map(Number);
  return startOfDay(min) + (h ?? 8) * 60 + (m ?? 0);
}

/** The clock's range: from the snapshot (or Lena's last action) to the end of the simulated day (I11, I18). */
export function clockRange(data: KumulusData, lastActionAt: Minutes | null): { min: Minutes; max: Minutes; snapshot: Minutes } {
  const snapshot = toMin(data.meta.snapshot_at);
  const max = Math.max(workdayStart(data, snapshot + 1440), snapshot + 1440);
  return { snapshot, min: Math.max(snapshot, lastActionAt ?? snapshot), max };
}

export interface ClockJump {
  at: Minutes;
  label: string;
}

/**
 * Quick jumps for the clock (14.3), all from the data: the start of the working day, the hard deadlines of the
 * snapshot's day, the first R7 deadline of the storm replies, and the end of the range.
 */
export function clockJumps(data: KumulusData, items: WorkItem[], range: { min: Minutes; max: Minutes; snapshot: Minutes }): ClockJump[] {
  const { snapshot, min, max } = range;
  const jumps = new Map<Minutes, string>();
  const add = (at: Minutes, label: string) => {
    if (at >= min && at <= max && !jumps.has(at)) jumps.set(at, label);
  };
  add(workdayStart(data, snapshot), 'Start of work');
  for (const it of items)
    for (const d of it.deadlines)
      if (d.hard) {
        const due = toMin(d.due_at);
        if (due >= snapshot && due < endOfDay(snapshot)) add(due, deadlineName(d.kind));
      }
  const firstR7 = items
    .filter((it) => it.storm)
    .map(replySlaDue)
    .filter((due): due is Minutes => due !== null && due >= snapshot)
    .sort((a, b) => a - b)[0];
  if (firstR7 !== undefined) add(firstR7, 'First storm reply due (R7)');
  add(max, 'Next morning');
  return [...jumps].sort(([a], [b]) => a - b).map(([at, label]) => ({ at, label: `${formatTime(at)} ${label}` }));
}

/** The clock as the domain needs it. */
export function makeClock(data: KumulusData, offset: Minutes): Clock {
  return { now: toMin(data.meta.snapshot_at) + offset, dueNowWindow: data.rules.thresholds.due_now_window_minutes };
}
