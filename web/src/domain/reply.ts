/**
 * The reply of a case as it stands now (SPEC 11.1, 12.2, 14.4). Three things can change the pipeline's prepared
 * text before it goes out:
 *
 *   answers   an answer Lena approved once for a question type fills every open slot with that key (D6, P4)
 *   Lena      her own text, autosaved while she edits (app_texts); approved answers never overwrite it, the case
 *             says "An approved answer is available" instead
 *   link      a rejected policy link replaces the reply with the request for the policy number (I18)
 *
 * The flags of the reply are the pipeline's while its text is the one the pipeline checked, and a live check of
 * the text otherwise (checks.ts, the same rules). Its status is what the list shows (10.2).
 */
import type { Flag, KumulusData, SuggestedMessage, WorkItem } from './types';
import type { WorkspaceView } from './workspace';
import { applyAnswer, openSlotCount, parseSlots } from './placeholders';
import { applyingFlags, customerMessage, rejectedLink, type RowStatus } from './caseState';
import { checkText, contextFor, stripResendR1Flags } from './checks';
import type { Minutes } from './time';

export type ReplySource = 'prepared' | 'answers' | 'lena';

export interface CurrentReply {
  /** The prepared message the reply starts from (the policy-number request after a rejected link), or null. */
  msg: SuggestedMessage | null;
  /** The prepared text with every approved answer filled in ('' without a prepared message). */
  base: string;
  /** What would go out now: Lena's text if she has one, else `base`. */
  text: string;
  source: ReplySource;
  /** The claim whose policy link Lena rejected, or null. */
  rejected: string | null;
  /** Question types with an approved answer whose slot is still open in Lena's own text. */
  answersAvailable: string[];
}

/** The prepared text with the approved answers filled into their slots. */
export function withAnswers(text: string, answers: WorkspaceView['answers']): string {
  let out = text;
  for (const a of answers.values()) out = applyAnswer(out, a.intent, a.text);
  return out;
}

/** The reply of the case now. */
export function currentReply(it: WorkItem, ws: WorkspaceView): CurrentReply {
  const rejected = rejectedLink(it, ws);
  const msg = rejected ? it.link_rejected_reply : customerMessage(it);
  const base = msg ? withAnswers(msg.text, ws.answers) : '';
  const own = ws.texts.get(it.id);
  const text = own ?? base;
  const source: ReplySource = own !== undefined ? 'lena' : msg && base !== msg.text ? 'answers' : 'prepared';
  const answersAvailable =
    source === 'lena' ? [...new Set(parseSlots(text).flatMap((s) => (s.key && ws.answers.has(s.key) ? [s.key] : [])))] : [];
  return { msg, base, text, source, rejected, answersAvailable };
}

/** A live check of a text for a case (checks.ts with the case's context at the clock). */
export type TextCheck = (it: WorkItem, text: string) => Flag[];

/**
 * The live check at the clock's time, remembering results: the list asks for the same texts again whenever it
 * recomputes, and only the day of the clock matters to the check (hard deadlines today, weekday).
 */
export function makeLiveCheck(data: KumulusData, now: Minutes): TextCheck {
  const cache = new Map<string, Flag[]>();
  return (it, text) => {
    const key = `${it.id}\u0000${text}`;
    let flags = cache.get(key);
    if (!flags) {
      flags = checkText(text, contextFor(data, it, it.master_claim_id, now), data.rules.checks, data.rules.intents);
      cache.set(key, flags);
    }
    return flags;
  };
}

/**
 * The flags that apply to the reply now: the pipeline's while the text is the one it checked, a live check of any
 * other text. A data gate (LINK_UNCONFIRMED) stays on any text until Lena lifts it (D-11).
 */
export function replyFlags(reply: CurrentReply, it: WorkItem, ws: WorkspaceView, live: TextCheck): Flag[] {
  if (reply.msg && reply.text === reply.msg.text) return applyingFlags(reply.msg.check?.flags ?? [], it, ws);
  return liveFlags(it, reply.msg, reply.text, ws, live);
}

/** A live check of a text for the case, with the data gates of its prepared message that still apply (D-11). */
export function liveFlags(it: WorkItem, msg: SuggestedMessage | null, text: string, ws: WorkspaceView, live: TextCheck): Flag[] {
  const gates = applyingFlags((msg?.check?.flags ?? []).filter((f) => f.gate), it, ws);
  if (!text.trim()) return gates;
  let checked = live(it, text);
  // Same exemption as the pipeline: a resend quotes Lena's earlier wording, not a new cover promise.
  if (msg?.origin === 'resend_of_lena_message') checked = stripResendR1Flags(checked);
  return [...gates, ...checked];
}

/**
 * The status of a case that isn't done (10.2): blocked by a flag, needing Lena (open parts, a warning, a step
 * before sending, a rejected link), or ready to approve as it is. Open [[LENA]] parts mean "Needs you": they are
 * Lena's to fill in, not a fault of the text, so the live check's OPEN_SLOT doesn't count here.
 */
/**
 * The status of a reply and, in Lena's words, every reason for it (7 Dec). The list shows the status, the case
 * shows the reasons under it; both come from this one function, so the banner can't say something the list doesn't.
 * Before, each branch returned a bare status and the case showed one fixed sentence per status, whatever the reason.
 */
export interface ReplyNeeds {
  status: Exclude<RowStatus, 'done'>;
  /** What stands between the reply and sending it, one line each; empty when the reply is ready. */
  reasons: string[];
}

export function replyNeeds(it: WorkItem, reply: CurrentReply, flags: Flag[], kept: (promise: string) => boolean = () => false): ReplyNeeds {
  if (reply.rejected)
    return { status: 'needs_you', reasons: [`You rejected the policy link of ${reply.rejected}: the reply now asks for the policy number. Read it before it goes out.`] };
  if (!reply.msg?.check && reply.source !== 'lena')
    return it.lane === 'no_action' || it.lane === 'follow_up'
      ? { status: 'ready', reasons: [] }
      : { status: 'needs_you', reasons: ['No reply is prepared for this case: decide whether the customer needs one.'] };
  const relevant = flags.filter((f) => f.id !== 'OPEN_SLOT');
  const blocks = relevant.filter((f) => f.severity === 'block');
  if (blocks.length) return { status: 'blocked', reasons: blocks.map((f) => f.message) };
  const reasons: string[] = [];
  const slots = openSlotCount(reply.text);
  if (slots > 0) reasons.push(`Fill in the ${slots === 1 ? 'part' : `${slots} parts`} of the reply marked for you.`);
  for (const f of relevant.filter((x) => x.severity === 'warn')) reasons.push(`Check: ${f.message}`);
  // What the reply promises Lena does as well (before_sending), so the case isn't ready until she has seen it.
  for (const step of reply.msg?.before_sending ?? []) if (!kept(step)) reasons.push(`The reply promises this, so do it as well: ${step}.`);
  return { status: reasons.length ? 'needs_you' : 'ready', reasons };
}

/** The status alone (the list, the batch, the counts). */
export function replyStatus(it: WorkItem, reply: CurrentReply, flags: Flag[], kept?: (promise: string) => boolean): Exclude<RowStatus, 'done'> {
  return replyNeeds(it, reply, flags, kept).status;
}

/**
 * The row status of an item (10.2). Done comes from Lena's work; otherwise the reply as it stands now decides:
 * the prepared text, with approved answers filled in, or Lena's own, each with the flags that apply.
 */
export function rowStatus(it: WorkItem, ws: WorkspaceView, done: boolean, live: TextCheck): RowStatus {
  if (done) return 'done';
  const reply = currentReply(it, ws);
  return replyStatus(it, reply, replyFlags(reply, it, ws, live));
}
