// Time handling. All timestamps in the data are Europe/Berlin wall-clock strings without
// an offset ("2026-07-14T08:00"). We map them to "wall-clock minutes" via Date.UTC and format
// them with timeZone 'UTC', so the viewer's own time zone can never shift a deadline.

export type Minutes = number;

const TS = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?/;

export function toMin(ts: string): Minutes {
  const m = TS.exec(ts);
  if (!m) throw new Error(`Not a local timestamp: ${ts}`);
  const [, y, mo, d, h, mi] = m;
  return Date.UTC(Number(y), Number(mo) - 1, Number(d), Number(h ?? 0), Number(mi ?? 0)) / 60_000;
}

export function fromMin(min: Minutes): string {
  return new Date(min * 60_000).toISOString().slice(0, 16);
}

const fmtTime = new Intl.DateTimeFormat('en-GB', { timeZone: 'UTC', hour: '2-digit', minute: '2-digit' });
const fmtDay = new Intl.DateTimeFormat('en-GB', { timeZone: 'UTC', weekday: 'short', day: 'numeric', month: 'short' });

/** "18:34" */
export const formatTime = (min: Minutes): string => fmtTime.format(min * 60_000);
/** "Tue 14 Jul" */
export const formatDay = (min: Minutes): string => fmtDay.format(min * 60_000);

const dayOf = (min: Minutes): number => Math.floor(min / 1440);

/** "18:34" on the same day as `now`, otherwise "Wed 15 Jul, 07:36". */
export function formatDue(due: Minutes, now: Minutes): string {
  return dayOf(due) === dayOf(now) ? formatTime(due) : `${formatDay(due)}, ${formatTime(due)}`;
}

/** "in 2 h 15 min", "overdue by 30 min", "in 3 days", "overdue by 24 days" */
export function countdown(due: Minutes, now: Minutes): string {
  const diff = due - now;
  const abs = Math.abs(diff);
  const text =
    abs < 60 ? `${abs} min`
    : abs < 48 * 60 ? `${Math.floor(abs / 60)} h${abs % 60 ? ` ${abs % 60} min` : ''}`
    : `${Math.round(abs / 1440)} days`;
  return diff >= 0 ? `in ${text}` : `overdue by ${text}`;
}

/** Due buckets, recomputed for the simulated clock. Used for sorting and for the "Due" tab. */
export type DueBucket = 'overdue' | 'next_2h' | 'later_today' | 'tomorrow' | 'later' | 'none';

export const DUE_BUCKETS: { id: DueBucket; title: string }[] = [
  { id: 'overdue', title: 'Overdue' },
  { id: 'next_2h', title: 'Due in the next 2 hours' },
  { id: 'later_today', title: 'Due later today' },
  { id: 'tomorrow', title: 'Due tomorrow' },
  { id: 'later', title: 'Due later' },
  { id: 'none', title: 'No deadline' },
];

export function dueBucket(due: Minutes | null, now: Minutes): DueBucket {
  if (due === null) return 'none';
  if (due < now) return 'overdue';
  if (due - now <= 120) return 'next_2h';
  if (dayOf(due) === dayOf(now)) return 'later_today';
  if (dayOf(due) === dayOf(now) + 1) return 'tomorrow';
  return 'later';
}

export const DUE_BUCKET_RANK: Record<DueBucket, number> = {
  overdue: 0, next_2h: 1, later_today: 2, tomorrow: 3, later: 4, none: 5,
};
