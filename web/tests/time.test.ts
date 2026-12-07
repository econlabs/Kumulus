/** Time handling (SPEC 7.3): wall-clock minutes, formatting and countdowns. */
import { describe, expect, it } from 'vitest';
import { countdown, dueBucket, dueBuckets, formatDue, formatTime, toMin } from '../src/domain/time';
import { clockAt, loadData } from './support/data';

describe('time', () => {
  const data = loadData();
  const now = toMin(data.meta.snapshot_at);

  it('reads the snapshot as wall-clock time', () => {
    expect(formatTime(now)).toBe('07:45');
  });

  it('counts down to a deadline and past it', () => {
    expect(countdown(toMin('2026-07-14T12:00'), now)).toBe('in 4 h 15 min');
    expect(countdown(toMin('2026-07-14T12:00'), toMin('2026-07-14T12:30'))).toBe('overdue by 30 min');
  });

  it('names the day of a deadline on another day', () => {
    expect(formatDue(toMin('2026-07-15T07:36'), now)).toBe('Wed 15 Jul, 07:36');
  });

  it('takes the due-now window from config.yaml', () => {
    const clock = clockAt('2026-07-14T10:00');
    expect(clock.dueNowWindow).toBe(data.rules.thresholds.due_now_window_minutes);
    expect(dueBucket(toMin('2026-07-14T12:00'), clock)).toBe('due_now');
    expect(dueBucket(toMin('2026-07-14T12:01'), clock)).toBe('later_today');
    expect(dueBuckets(120)[1]?.title).toBe('Due in the next 2 hours');
    expect(dueBuckets(60)[1]?.title).toBe('Due in the next hour');
  });
});
