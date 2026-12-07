/**
 * The state of one case for the Claims pane (SPEC 10.2, 11): its prepared customer reply, the flags that still
 * apply to it, and the row status (needs you, ready, blocked, done).
 *
 * The pipeline checked every prepared reply. Two things can change it in the app: Lena confirms the policy links
 * the pipeline gated (D-11 lifts LINK_UNCONFIRMED), or she edits the text (the live check runs on her text).
 */
import type { Flag, SuggestedMessage, WorkItem } from './types';
import type { WorkspaceView } from './workspace';
import { openSlotCount } from './placeholders';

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

/**
 * The row status of an item (10.2). Done comes from Lena's work; otherwise the prepared reply decides: blocked by
 * a flag, open slots or warnings that need her, or ready to approve as it is. An item with nothing to send is ready
 * to be checked off; one where Lena must act without a prepared reply needs her.
 */
export function rowStatus(it: WorkItem, ws: WorkspaceView, done: boolean): RowStatus {
  if (done) return 'done';
  if (rejectedLink(it, ws)) return 'needs_you';
  const msg = customerMessage(it);
  if (!msg || !msg.check) return it.lane === 'no_action' || it.lane === 'follow_up' ? 'ready' : 'needs_you';
  const flags = applyingFlags(msg.check.flags, it, ws);
  if (blocking(flags).length) return 'blocked';
  if (openSlotCount(msg.text) > 0 || flags.some((f) => f.severity === 'warn') || msg.needs_lena) return 'needs_you';
  return 'ready';
}
