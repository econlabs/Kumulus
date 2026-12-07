/**
 * Building workspace views for tests: what Lena would have done, without a database.
 */
import { EMPTY_WORKSPACE, type SentMessage, type WorkspaceView } from '../../src/domain/workspace';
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
