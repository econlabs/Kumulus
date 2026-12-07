/**
 * The words of the Activity pane (14.6): the names of the kinds of work and one line per action saying what Lena
 * did. Team and party names come from rules.json ("workspace"), question labels from the pipeline.
 */
import type { WorkspaceRules } from '../domain/types';
import type { ActivityEntry } from '../domain/workspace';
import type { ActivityKind } from '../domain/activity';
import { channelLabel } from './channels';

/** The kinds of work, for the filter. */
export const KIND_LABELS: Record<ActivityKind, string> = {
  reply: 'Replies to customers',
  call: 'Calls',
  lawyer: 'Messages to lawyers and others',
  handover: 'Handovers',
  answer: 'Answers approved once',
  link: 'Policy link decisions',
  state: 'Holds, closes, checks',
  split: 'Not the same damage',
  draft: 'AI drafts discarded',
  undo: 'Undos',
};

/** One line in words: what Lena did, to whom, with the payload's details. */
export function describe(e: ActivityEntry, rules: WorkspaceRules, questionLabels: Record<string, string>): string {
  const p = e.payload;
  const reason = typeof p.reason === 'string' && p.reason ? `: ${p.reason}` : '';
  switch (e.type) {
    case 'send_reply':
      return e.message?.toParty === 'customer'
        ? `Reply to the customer (${channelLabel(e.message.channel)})`
        : `Message to the ${(rules.parties[e.message?.toParty ?? 'other'] ?? 'someone else').toLowerCase()}`;
    case 'log_call':
      return 'Call logged';
    case 'send_internal':
      return `Handover to ${rules.teams[e.handover?.toTeam ?? ''] ?? e.handover?.toTeam ?? 'a team'}${e.handover?.subject ? `: ${e.handover.subject}` : ''}`;
    case 'approve_answer':
      return `Answer approved once: ${questionLabels[String(p.intent)] ?? String(p.intent)}`;
    case 'confirm_link':
      return `Policy link confirmed (${e.claimId} to ${String(p.policy_id ?? '–')})`;
    case 'reject_link':
      return `Policy link rejected (${e.claimId}, not ${String(p.policy_id ?? '–')})`;
    case 'hold':
      return `On hold until ${String(p.until ?? '').replace('T', ' ')}${reason}`;
    case 'close':
      return `Closed${reason}`;
    case 'reopen':
      return 'Reopened';
    case 'checked':
      return 'Checked, nothing to do';
    case 'split':
      return `Not the same damage: ${e.claimId}${reason}`;
    case 'discard_ai_draft':
      return `AI draft ${String(p.draft_id ?? '')} discarded`;
    case 'undo':
      return `Undid action ${e.undoes ?? ''}`;
    default:
      return e.type;
  }
}
