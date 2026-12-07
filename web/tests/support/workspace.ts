/**
 * Building workspace views for tests: what Lena would have done, without a database.
 */
import { EMPTY_WORKSPACE, type Handover, type SentMessage, type WorkspaceView } from '../../src/domain/workspace';
import { toMin } from '../../src/domain/time';

/** A workspace in which Lena sent one compliant reply to the customer on each of these items at `at`. */
export function repliesAt(itemIds: string[], at: string): WorkspaceView {
  const messages: SentMessage[] = itemIds.map((itemId, i) => ({
    id: `APP-MSG-${String(i + 1).padStart(4, '0')}`,
    actionId: i + 1,
    itemId,
    claimId: itemId,
    channel: 'app',
    toParty: 'customer',
    at: toMin(at),
    recipient: 'Kumulus app',
    body: 'Hello',
    provenance: 'template',
    blockFlags: [],
    openSlots: 0,
    answersDeadline: null,
  }));
  return { ...EMPTY_WORKSPACE, messages, actions: messages.length, lastActionAt: toMin(at) };
}

/** A workspace in which Lena approved these items in one batch at `at`: each one's Dekra request first, then its reply. */
export function batchApprovedAt(itemIds: string[], at: string): WorkspaceView {
  const replies = repliesAt(itemIds, at);
  const handovers: Handover[] = itemIds.map((itemId, i) => ({
    id: `INT-${String(i + 1).padStart(4, '0')}`,
    actionId: itemIds.length + i + 1,
    itemId,
    toTeam: 'dekra',
    at: toMin(at),
    body: 'Assessment request',
    answersDeadline: null,
  }));
  return { ...replies, handovers, actions: replies.actions + handovers.length };
}
