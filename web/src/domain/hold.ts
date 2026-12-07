/**
 * Putting a case on hold (SPEC 10.2, I18): a hold needs a reason and a date, and it never hides a deadline. The
 * dialog names every open deadline that falls before the date, because each one pulls the case back into step 1
 * when it comes near (D-12, D-14).
 */
import type { Deadline, WorkItem } from './types';
import { toMin, type Clock, type Minutes } from './time';
import type { MetCheck } from './steps';

/** The open deadlines of the item that fall due before `until`. */
export function deadlinesBefore(it: WorkItem, until: Minutes, isMet: MetCheck): Deadline[] {
  return it.deadlines.filter((d) => !isMet(it.id, d.kind) && toMin(d.due_at) < until);
}

/** Why a hold can't be recorded yet, or null (both a reason and a date in the future are required). */
export function holdProblem(until: Minutes | null, reason: string, clock: Clock): string | null {
  if (until === null) return 'Choose the date and time the case comes back.';
  if (until <= clock.now) return 'The date must be after the current time.';
  if (!reason.trim()) return 'Say why the case waits (for example "Customer abroad until Wednesday").';
  return null;
}
