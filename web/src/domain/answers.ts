/**
 * Answer once (SPEC 12.2, decision D6): one answer per question type, filled into every reply that has an open
 * part of that type ([[LENA#intent: …]], P4).
 *
 * Which replies an answer reaches, and what it would do to each of them, is worked out here from the pipeline's
 * prepared texts, Lena's work and the live check. Approving writes nothing into the replies themselves: the reply
 * of a case is always derived (reply.ts), so undoing the approval brings the open parts back.
 */
import type { Flag, WorkItem } from './types';
import type { WorkspaceView } from './workspace';
import type { RowStatus } from './caseState';
import { applyAnswer, parseSlots } from './placeholders';
import { currentReply, liveFlags, replyStatus, withAnswers, type TextCheck } from './reply';

/** The cases an answer of this type reaches: prepared replies it fills, and texts of Lena's it is only offered to. */
export interface AnswerTargets {
  /** Open cases whose prepared reply has a slot of this type: the answer fills it. */
  prepared: WorkItem[];
  /** Open cases where Lena wrote her own text that still has a slot of this type: never overwritten. */
  own: WorkItem[];
}

/** True if the text has an open part of this question type. */
const hasSlot = (text: string, intent: string): boolean => parseSlots(text).some((s) => s.key === intent);

/** The open cases an answer of this type reaches. */
export function answerTargets(items: WorkItem[], ws: WorkspaceView, intent: string, isDone: (id: string) => boolean): AnswerTargets {
  const prepared: WorkItem[] = [];
  const own: WorkItem[] = [];
  for (const it of items) {
    if (isDone(it.id)) continue;
    const reply = currentReply(it, ws);
    if (reply.source === 'lena') {
      if (hasSlot(reply.text, intent)) own.push(it);
    } else if (reply.msg && hasSlot(reply.msg.text, intent)) {
      prepared.push(it);
    }
  }
  return { prepared, own };
}

/** What an answer does to one prepared reply. */
export interface AnswerResult {
  it: WorkItem;
  text: string;
  flags: Flag[];
  status: Exclude<RowStatus, 'done'>;
}

/** The flags an answer raises, each with the replies it is raised on. */
export interface FlagCount {
  id: string;
  severity: Flag['severity'];
  /** The message of the first reply it was raised on (the check explains it there). */
  message: string;
  items: string[];
}

export interface AnswerPreview {
  results: AnswerResult[];
  byStatus: Record<Exclude<RowStatus, 'done'>, number>;
  /** Flags on the replies after the answer, most frequent first; parts still open count as OPEN_SLOT. */
  flags: FlagCount[];
}

/**
 * The live check of a draft answer on every reply it would fill (14.4): the prepared text with the other approved
 * answers and this draft filled in, checked like any text Lena edits. A data gate (LINK_UNCONFIRMED) stays.
 */
export function previewAnswer(items: WorkItem[], ws: WorkspaceView, intent: string, draft: string, live: TextCheck): AnswerPreview {
  const others = new Map([...ws.answers].filter(([key]) => key !== intent));
  const results = items.map((it): AnswerResult => {
    const reply = currentReply(it, { ...ws, answers: others });
    // An empty draft leaves the part open (filling a slot with nothing would remove it).
    const prepared = reply.msg ? withAnswers(reply.msg.text, others) : reply.text;
    const text = draft.trim() ? applyAnswer(prepared, intent, draft) : prepared;
    // Always the live check, so every reply is judged the same way, open parts included (OPEN_SLOT).
    const flags = liveFlags(it, reply.msg, text, ws, live);
    return { it, text, flags, status: replyStatus(it, { ...reply, base: text, text, source: 'answers' }, flags) };
  });
  const byStatus = { ready: 0, needs_you: 0, blocked: 0 };
  const counts = new Map<string, FlagCount>();
  for (const r of results) {
    byStatus[r.status] += 1;
    for (const f of r.flags) {
      const c = counts.get(f.id) ?? { id: f.id, severity: f.severity, message: f.message, items: [] };
      if (!c.items.includes(r.it.id)) c.items.push(r.it.id);
      counts.set(f.id, c);
    }
  }
  const rank = { block: 0, warn: 1, info: 2 } as const;
  const flags = [...counts.values()].sort((a, b) => rank[a.severity] - rank[b.severity] || b.items.length - a.items.length);
  return { results, byStatus, flags };
}

/** Why an answer can't be approved yet, or null: it must say something and leave no part for Lena open. */
export function answerProblem(draft: string): string | null {
  if (!draft.trim()) return 'Write the answer first.';
  if (/\[\[LENA/.test(draft)) return 'The answer still has a [[LENA]] part: write it out.';
  return null;
}
