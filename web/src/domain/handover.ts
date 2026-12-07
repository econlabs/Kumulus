/**
 * The handover for a colleague taking over (SPEC 14.6, decision E4): what is still open by step, what is on hold
 * until when, which hard deadlines are left today, and the notes Lena wrote (calls, holds, closes, splits). Plain
 * text, so it can be copied into a mail or a chat.
 *
 * Everything here is read from the work plan, the clock and Lena's record; nothing is decided anew.
 */
import type { WorkItem } from './types';
import type { Step } from './steps';
import type { ActivityEntry } from './workspace';
import { formatDay, formatDueShort, formatTime, type Minutes } from './time';

export interface HandoverInput {
  handler: string;
  now: Minutes;
  total: number;
  doneToday: number;
  closed: number;
  /** Open work items per step of the work plan, in the plan's order; empty steps are left out. */
  open: { step: Step; items: WorkItem[] }[];
  /** Hard deadlines of today not met at the clock's time, by due time (passed ones are marked). */
  hardLeft: { due: Minutes; title: string; it: WorkItem }[];
  holds: { it: WorkItem; until: Minutes; reason: string }[];
  /** The actions that still stand, oldest first (calls, holds, closes, splits carry Lena's notes). */
  record: readonly ActivityEntry[];
  /** The case an action belongs to now (I18). */
  caseOf(e: ActivityEntry): WorkItem | null;
}

/** How many cases a step lists by name before "and n more". */
const NAMED = 3;

/** "KS-26-104111, Hannes Thaler" */
const who = (it: WorkItem): string => `${it.id}, ${it.customer.name}`;

/** The note an action carries, or null: the text of a logged call, the reason of a hold, close or split. */
function noteOf(e: ActivityEntry): string | null {
  if (e.type === 'log_call' && e.message?.body) return `Call: ${e.message.body}`;
  const reason = typeof e.payload.reason === 'string' ? e.payload.reason.trim() : '';
  if (!reason) return null;
  if (e.type === 'hold') return `On hold: ${reason}`;
  if (e.type === 'close') return `Closed: ${reason}`;
  if (e.type === 'split') return `Not the same damage (${e.claimId}): ${reason}`;
  return null;
}

/** The handover as plain text. */
export function handoverText(h: HandoverInput): string {
  const lines: string[] = [];
  lines.push(`Handover from ${h.handler}, ${formatDay(h.now)}, ${formatTime(h.now)} (simulated time)`, '');
  lines.push(`Done today: ${h.doneToday} of ${h.total} work items${h.closed ? `, ${h.closed} of them closed` : ''}.`, '');

  lines.push('Still open, by step');
  if (!h.open.length) lines.push('  Nothing.');
  for (const { step, items } of h.open) {
    const named = items.slice(0, NAMED).map(who).join('; ');
    const more = items.length > NAMED ? `; and ${items.length - NAMED} more` : '';
    lines.push(`  ${step.n} ${step.title}: ${items.length} (${named}${more})`);
  }
  lines.push('');

  lines.push('Hard deadlines left today');
  if (!h.hardLeft.length) lines.push('  None.');
  for (const d of h.hardLeft) lines.push(`  ${formatDueShort(d.due, h.now)}${d.due < h.now ? ' (passed)' : ''} ${d.title}: ${who(d.it)}`);
  lines.push('');

  lines.push('On hold');
  if (!h.holds.length) lines.push('  Nothing.');
  for (const x of h.holds) lines.push(`  ${who(x.it)} until ${formatDay(x.until)}, ${formatTime(x.until)}: ${x.reason}`);
  lines.push('');

  const notes = h.record.flatMap((e) => {
    const note = noteOf(e);
    if (!note) return [];
    const it = h.caseOf(e);
    return [`  ${formatDueShort(e.at, h.now)} ${it ? who(it) : (e.itemId ?? '')}: ${note}`];
  });
  lines.push('Notes');
  lines.push(...(notes.length ? notes : ['  None.']));
  return lines.join('\n') + '\n';
}
