/**
 * Time handling (SPEC 7.3, 14.3).
 *
 * Every timestamp in the data is a Europe/Berlin wall-clock string without an offset ("2026-07-14T08:00").
 * We map it to "wall-clock minutes" with Date.UTC and format with timeZone 'UTC', so the viewer's own time zone
 * can never shift a deadline: a viewer in New York sees the same 18:34 as one in Munich.
 *
 * The simulated clock is a `Clock`: the minute it shows, plus the due-now window from config.yaml (D-14), which
 * decides what counts as "due in the next hours". No threshold is written here; it comes from the data (I12).
 */

export type Minutes = number;

/** The simulated "now" and the due-now window (config.yaml `due_now_window_minutes`). */
export interface Clock {
  now: Minutes;
  dueNowWindow: Minutes;
}

const TS = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?/;

/** "2026-07-14T08:00" -> wall-clock minutes. Throws on anything that isn't a local timestamp. */
export function toMin(ts: string): Minutes {
  const m = TS.exec(ts);
  if (!m) throw new Error(`Not a local timestamp: ${ts}`);
  const [, y, mo, d, h, mi] = m;
  return Date.UTC(Number(y), Number(mo) - 1, Number(d), Number(h ?? 0), Number(mi ?? 0)) / 60_000;
}

/** Wall-clock minutes -> "2026-07-14T08:00". */
export function fromMin(min: Minutes): string {
  return new Date(min * 60_000).toISOString().slice(0, 16);
}

const fmtTime = new Intl.DateTimeFormat('en-GB', { timeZone: 'UTC', hour: '2-digit', minute: '2-digit' });
const fmtDay = new Intl.DateTimeFormat('en-GB', { timeZone: 'UTC', weekday: 'short', day: 'numeric', month: 'short' });

/** "18:34" */
export const formatTime = (min: Minutes): string => fmtTime.format(min * 60_000);
/** "Tue 14 Jul" */
export const formatDay = (min: Minutes): string => fmtDay.format(min * 60_000);

/** The day number of a minute (days since 1970), to compare days without time zones. */
export const dayOf = (min: Minutes): number => Math.floor(min / 1440);
/** Midnight at the start of the day of `min`. */
export const startOfDay = (min: Minutes): Minutes => dayOf(min) * 1440;
/** Midnight at the end of the day of `min` (the start of the next day). */
export const endOfDay = (min: Minutes): Minutes => (dayOf(min) + 1) * 1440;

/** "18:34" on the same day as `now`, otherwise "Wed 15 Jul, 07:36". */
export function formatDue(due: Minutes, now: Minutes): string {
  return dayOf(due) === dayOf(now) ? formatTime(due) : `${formatDay(due)}, ${formatTime(due)}`;
}

const fmtWeekday = new Intl.DateTimeFormat('en-GB', { timeZone: 'UTC', weekday: 'short' });

/** "18:34" on the same day as `now`, otherwise "Wed 07:36" (for tight places; formatDue names the date). */
export function formatDueShort(due: Minutes, now: Minutes): string {
  return dayOf(due) === dayOf(now) ? formatTime(due) : `${fmtWeekday.format(due * 60_000)} ${formatTime(due)}`;
}

/** A duration in words: "45 min", "4 h 15 min", "3 days". */
export function formatDuration(minutes: Minutes): string {
  const abs = Math.abs(minutes);
  if (abs < 60) return `${abs} min`;
  if (abs < 48 * 60) return `${Math.floor(abs / 60)} h${abs % 60 ? ` ${abs % 60} min` : ''}`;
  return `${Math.round(abs / 1440)} days`;
}

/** A window in words: "2 hours", "1 hour", "90 minutes". */
export function formatWindow(minutes: Minutes): string {
  if (minutes % 60 !== 0) return `${minutes} minutes`;
  const h = minutes / 60;
  return `${h} hour${h === 1 ? '' : 's'}`;
}

/** "in 2 h 15 min", "overdue by 30 min", "in 3 days", "overdue by 24 days" */
export function countdown(due: Minutes, now: Minutes): string {
  const text = formatDuration(due - now);
  return due - now >= 0 ? `in ${text}` : `overdue by ${text}`;
}

/** Due buckets, recomputed for the simulated clock. Used for sorting and for the "Due" tab. */
export type DueBucket = 'overdue' | 'due_now' | 'later_today' | 'tomorrow' | 'later' | 'none';

/** The buckets in their order, with titles that name the due-now window ("Due in the next 2 hours"). */
export function dueBuckets(dueNowWindow: Minutes): { id: DueBucket; title: string }[] {
  return [
    { id: 'overdue', title: 'Overdue' },
    { id: 'due_now', title: `Due in the next ${dueNowWindow === 60 ? 'hour' : formatWindow(dueNowWindow)}` },
    { id: 'later_today', title: 'Due later today' },
    { id: 'tomorrow', title: 'Due tomorrow' },
    { id: 'later', title: 'Due later' },
    { id: 'none', title: 'No deadline' },
  ];
}

/** Which bucket a due time falls into at the clock's time. */
export function dueBucket(due: Minutes | null, clock: Clock): DueBucket {
  const { now, dueNowWindow } = clock;
  if (due === null) return 'none';
  if (due < now) return 'overdue';
  if (due - now <= dueNowWindow) return 'due_now';
  if (dayOf(due) === dayOf(now)) return 'later_today';
  if (dayOf(due) === dayOf(now) + 1) return 'tomorrow';
  return 'later';
}

/** Sort rank of each bucket (overdue first). */
export const DUE_BUCKET_RANK: Record<DueBucket, number> = {
  overdue: 0,
  due_now: 1,
  later_today: 2,
  tomorrow: 3,
  later: 4,
  none: 5,
};
