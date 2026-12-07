/**
 * The state of one case for the Claims pane (SPEC 10.2, 11): its prepared customer reply, the flags that still
 * apply to it, and the names of the row statuses (needs you, ready, blocked, done). The status itself depends on
 * the reply as it stands now and is decided in reply.ts.
 *
 * The pipeline checked every prepared reply. Two things can change it in the app: Lena confirms the policy links
 * the pipeline gated (D-11 lifts LINK_UNCONFIRMED), or she edits the text (the live check runs on her text).
 */
import type { Flag, SuggestedMessage, WorkItem } from './types';
import type { WorkspaceView } from './workspace';

/** The customer reply the pipeline prepared for the item, or null when there is nothing to send to the customer. */
export function customerMessage(it: WorkItem): SuggestedMessage | null {
  return it.suggested_messages.find((m) => m.to === 'customer') ?? null;
}

/** The prepared messages to someone other than the customer (workshop, Personenschaden team, team lead). */
export function internalMessages(it: WorkItem): SuggestedMessage[] {
  return it.suggested_messages.filter((m) => m.to !== 'customer');
}

/** True once Lena confirmed every policy link of the item that needed confirming (D-11). */
export function linksConfirmed(it: WorkItem, ws: WorkspaceView): boolean {
  return it.unconfirmed_links.every((claimId) => ws.links.get(claimId) === 'confirmed');
}

/** A policy link of the item that Lena rejected, or null: the case then asks the customer for the policy (I18). */
export function rejectedLink(it: WorkItem, ws: WorkspaceView): string | null {
  return it.unconfirmed_links.find((claimId) => ws.links.get(claimId) === 'rejected') ?? null;
}

/** The flags that still apply to a checked text: a data gate is lifted when Lena has dealt with it. */
export function applyingFlags(flags: Flag[], it: WorkItem, ws: WorkspaceView): Flag[] {
  return flags.filter((f) => !(f.gate && f.id === 'LINK_UNCONFIRMED' && linksConfirmed(it, ws)));
}

/** Blocking flags (severity block) among the flags. */
export const blocking = (flags: Flag[]): Flag[] => flags.filter((f) => f.severity === 'block');

export type RowStatus = 'needs_you' | 'ready' | 'blocked' | 'done';

export const ROW_STATUS_LABELS: Record<RowStatus, string> = {
  needs_you: 'Needs you',
  ready: 'Ready',
  blocked: 'Blocked',
  done: 'Done',
};
