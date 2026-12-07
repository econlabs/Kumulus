/**
 * Lena's actions on cases (SPEC 11.2, 14.1): each one becomes a NewAction for workspace.db, written by the worker in
 * one transaction. After writing, the workspace is re-read, a toast repeats the verb with "Undo" for 10 seconds, and
 * the caller may open the next case (I8).
 *
 * The texts and checks come from the pipeline or from Lena; this module only records what she did, when (the
 * simulated clock) and on which claims (I18).
 */
import { useCallback } from 'react';
import { useData } from '../../data/context';
import { useDb } from '../../db/context';
import { useClock } from '../../state/useClock';
import { useToast } from '../../components/Toast';
import { fromMin, type Minutes } from '../../domain/time';
import type { CurrentReply } from '../../domain/reply';
import type { Flag, SuggestedMessage, WorkItem } from '../../domain/types';
import type { CaseAction, HandoverPayload, MessagePayload, NewAction, StoredCheck } from '../../db/actions';
import { openSlotCount } from '../../domain/placeholders';
import { dekraRequest, type RequiredAction } from '../../domain/caseButtons';

/** The live check as stored with a sent message. */
export function storedCheck(flags: Flag[], text: string): StoredCheck {
  const verdict = flags.some((f) => f.severity === 'block') ? 'block' : flags.some((f) => f.severity === 'warn') ? 'review' : 'ok';
  return { verdict, flags: flags.map((f) => ({ id: f.id, severity: f.severity })), open_slots: openSlotCount(text) };
}

/** Where a sent text comes from: unchanged template or Claude text, or Lena's (edited or her own). */
export function provenanceOf(msg: SuggestedMessage | null, text: string, fromAiDraft = false): MessagePayload['provenance'] {
  if (fromAiDraft) return 'ai_draft_edited';
  if (!msg || msg.text !== text) return 'lena';
  return msg.origin === 'claude' ? 'claude' : msg.origin === 'resend_of_lena_message' ? 'lena' : 'template';
}

/** A reply as the send action takes it. */
export interface ReplyToSend {
  it: WorkItem;
  text: string;
  flags: Flag[];
  provenance: MessagePayload['provenance'];
  subject: string | null;
  /** The Dekra request (R6) is still open: it goes out first, with its prepared text, then the reply. */
  dekraFirst?: boolean;
}

/** The reply of a list row as it stands now, ready for the send action, with the Dekra request it waits for. */
export function replyToSend(row: { it: WorkItem; reply: CurrentReply; flags: Flag[]; openRequired: RequiredAction[] }): ReplyToSend {
  const { msg, text } = row.reply;
  return {
    it: row.it, text, flags: row.flags, provenance: provenanceOf(msg, text), subject: msg?.subject ?? null,
    dekraFirst: row.openRequired.some((a) => a.key === 'handover-dekra'),
  };
}

/** The id that ties the replies of one batch approval together ("B-2026-07-14T08:05-58"). */
export const batchId = (now: Minutes, count: number): string => `B-${fromMin(now)}-${count}`;

/** Distributes the NewAction fields every action has. */
type Specific = DistributiveOmit<CaseAction, 'itemId' | 'claimIds' | 'atSim' | 'dataVersion'>;
type DistributiveOmit<T, K extends PropertyKey> = T extends unknown ? Omit<T, K> : never;

export function useActions() {
  const { data } = useData();
  const { client, refresh } = useDb();
  const clock = useClock();
  const toast = useToast((s) => s.show);
  const dataVersion = data.meta.data_version ?? 'unknown';

  /** A complete action for an item at the clock's time. */
  const make = useCallback(
    (it: WorkItem, specific: Specific): NewAction =>
      ({ itemId: it.id, claimIds: it.claim_ids, atSim: fromMin(clock.now), dataVersion, claimId: it.master_claim_id, ...specific }) as NewAction,
    [clock.now, dataVersion],
  );

  /** Undo one action (from a toast or the case view). */
  const undo = useCallback(
    async (actionId: number) => {
      await client.undo(actionId, fromMin(clock.now), dataVersion);
      await refresh();
      toast('Undone');
    },
    [client, clock.now, dataVersion, refresh, toast],
  );

  /** Undo several actions (a batch), newest first, and re-read the workspace once. */
  const undoMany = useCallback(
    async (actionIds: number[]) => {
      for (const id of [...actionIds].sort((a, b) => b - a)) await client.undo(id, fromMin(clock.now), dataVersion);
      await refresh();
      toast(`Undone ${actionIds.length} ${actionIds.length === 1 ? 'action' : 'actions'}`);
    },
    [client, clock.now, dataVersion, refresh, toast],
  );

  /** Record actions, re-read the workspace, confirm with the verb and an Undo. */
  const record = useCallback(
    async (actions: NewAction[], verb: string) => {
      const rows = await client.act(actions);
      await refresh();
      if (rows.length === 1) toast(verb, { label: 'Undo', run: () => void undo(rows[0]!.id) });
      else toast(verb, { label: 'Undo all', run: () => void undoMany(rows.map((r) => r.id)) });
      return rows;
    },
    [client, refresh, toast, undo, undoMany],
  );

  return {
    undo,
    undoMany,
    /** Send a reply to the customer (or log that it was sent in a batch: several at once). */
    sendReplies: (items: ReplyToSend[], batch: string | null = null) => {
      // In the order of the case: the open Dekra request first, then the reply (one record, undone together).
      const dekra = items.filter((r) => r.dekraFirst).length;
      return record(
        items.flatMap(({ it, text, flags, provenance, subject, dekraFirst }) => [
          ...(dekraFirst
            ? [make(it, { type: 'send_internal', batchId: batch, handover: { toTeam: 'dekra', subject: `Claim ${it.id}`, body: dekraRequest(it), answersDeadline: null } })]
            : []),
          make(it, {
            type: 'send_reply',
            batchId: batch,
            message: { channel: it.reply_channel, toParty: 'customer', recipient: it.customer.contact, subject, body: text, provenance, check: storedCheck(flags, text) },
          }),
        ]),
        (items.length === 1 ? 'Sent' : `Sent ${items.length} replies`) +
          (dekra ? `${items.length === 1 ? ' with' : ', with'} ${dekra === 1 ? 'the Dekra request' : `${dekra} Dekra requests`} first` : '') +
          ' (simulated)',
      );
    },
    /** A call counts as the first reply (D-9); the note is what Lena agreed with the customer. */
    logCall: (it: WorkItem, note: string) =>
      record(
        [make(it, { type: 'log_call', message: { channel: 'call', toParty: 'customer', recipient: it.customer.phone, subject: null, body: note, provenance: 'lena', check: { verdict: 'ok', flags: [], open_slots: 0 } } })],
        'Call logged',
      ),
    /** A handover to a team, workshop or Dekra, naming the deadline it meets. */
    handover: (it: WorkItem, h: HandoverPayload) => record([make(it, { type: 'send_internal', handover: h })], 'Handover sent'),
    /** A message to the lawyer (I10); Lena writes it, it meets the lawyer's deadline. */
    answerLawyer: (it: WorkItem, body: string, recipient: string | null) =>
      record(
        [make(it, { type: 'send_reply', message: { channel: 'email', toParty: 'lawyer', recipient, subject: `Your letter about claim ${it.id}`, body, provenance: 'lena', check: { verdict: 'ok', flags: [], open_slots: 0 }, answersDeadline: 'lawyer_response' } })],
        'Sent to the lawyer (simulated)',
      ),
    confirmLink: (it: WorkItem, claimId: string) =>
      record([make(it, { type: 'confirm_link', claimId, policyId: it.policy_matches[claimId]?.policy_id ?? null })], 'Link confirmed'),
    rejectLink: (it: WorkItem, claimId: string) =>
      record([make(it, { type: 'reject_link', claimId, policyId: it.policy_matches[claimId]?.policy_id ?? null })], 'Link rejected'),
    split: (it: WorkItem, claimId: string, reason: string) => record([make(it, { type: 'split', claimId, reason })], 'Recorded: not the same damage'),
    hold: (it: WorkItem, until: string, reason: string) => record([make(it, { type: 'hold', until, reason })], 'Put on hold'),
    close: (it: WorkItem, reason: string | null) => record([make(it, { type: 'close', reason })], 'Closed'),
    reopen: (it: WorkItem) => record([make(it, { type: 'reopen' })], 'Reopened'),
    checked: (items: WorkItem[]) => record(items.map((it) => make(it, { type: 'checked' })), items.length === 1 ? 'Checked, nothing to do' : `Checked ${items.length} items, nothing to do`),
    discardDraft: (it: WorkItem, draftId: string) => record([make(it, { type: 'discard_ai_draft', draftId })], 'AI draft discarded'),
    /** Approve an answer once for a question type (D6): it fills every open slot with this key (P4). */
    approveAnswer: (intent: string, text: string, replies: number) =>
      record(
        [{ type: 'approve_answer', itemId: null, claimIds: [], intent, text, atSim: fromMin(clock.now), dataVersion }],
        `Answer approved for ${replies} ${replies === 1 ? 'reply' : 'replies'}`,
      ),
    /** Keep Lena's text while she edits (null forgets it). */
    saveText: (itemId: string, text: string | null) => client.saveText(itemId, text).then(refresh),
  };
}

export type Actions = ReturnType<typeof useActions>;
