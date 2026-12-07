/**
 * Turns the rows of workspace.db into the domain's WorkspaceView (src/domain/workspace.ts): times become
 * wall-clock minutes, the live-check result stored with each message becomes its block flags and open slots.
 */
import { toMin } from '../domain/time';
import type { ActivityEntry, ApprovedAnswer, Handover, ItemState, LoggedAction, SentMessage, WorkspaceView } from '../domain/workspace';
import type { WorkspaceRows } from './protocol';

/** The live check stored with a sent message (app_messages.check_json), as far as the one number needs it. */
interface StoredCheck {
  flags?: { id: string; severity: string }[];
  open_slots?: number;
}

/** Parse check_json; an unreadable value counts as "not checked", which makes the reply not compliant. */
function parseCheck(raw: unknown): { blockFlags: string[]; openSlots: number } {
  try {
    const check = JSON.parse(String(raw ?? '{}')) as StoredCheck;
    return {
      blockFlags: (check.flags ?? []).filter((f) => f.severity === 'block').map((f) => f.id),
      openSlots: check.open_slots ?? 0,
    };
  } catch {
    return { blockFlags: ['CHECK_UNREADABLE'], openSlots: 0 };
  }
}

const str = (v: unknown): string => String(v ?? '');
const strOrNull = (v: unknown): string | null => (v === null || v === undefined || v === '' ? null : String(v));

/** One app_messages row. */
function toMessage(r: Record<string, unknown>): SentMessage {
  return {
    id: str(r.id),
    actionId: Number(r.action_id),
    itemId: str(r.work_item_id),
    claimId: str(r.claim_id),
    channel: str(r.channel) as SentMessage['channel'],
    toParty: (strOrNull(r.to_party) ?? 'customer') as SentMessage['toParty'],
    at: toMin(str(r.sent_at_sim)),
    recipient: strOrNull(r.recipient),
    body: str(r.body),
    provenance: str(r.provenance) as SentMessage['provenance'],
    answersDeadline: strOrNull(r.answers_deadline),
    ...parseCheck(r.check_json),
  };
}

/** One app_internal row. */
function toHandover(r: Record<string, unknown>): Handover {
  return {
    id: str(r.id),
    actionId: Number(r.action_id),
    itemId: str(r.work_item_id),
    toTeam: str(r.to_team) as Handover['toTeam'],
    at: toMin(str(r.sent_at_sim)),
    body: str(r.body),
    answersDeadline: strOrNull(r.answers_deadline),
  };
}

/** One app_item_state row. */
function toState(r: Record<string, unknown>): ItemState {
  const until = strOrNull(r.hold_until);
  return {
    itemId: str(r.work_item_id),
    state: str(r.state) as ItemState['state'],
    holdUntil: until ? toMin(until) : null,
    reason: strOrNull(r.reason),
    at: toMin(str(r.updated_at_sim)),
  };
}

/** One app_actions row of the log. */
function toLogged(r: Record<string, unknown>): LoggedAction {
  const payload = parseJson<Record<string, unknown>>(r.payload_json, {});
  return {
    id: Number(r.id),
    type: str(r.type),
    itemId: str(r.work_item_id),
    claimId: str(r.claim_id ?? r.work_item_id),
    at: toMin(str(r.at_sim)),
    atReal: str(r.at_real),
    batchId: strOrNull(r.batch_id),
    payload,
  };
}

/** A JSON column, or the fallback when it can't be read (an unreadable payload shows as empty in Activity). */
function parseJson<T>(raw: unknown, fallback: T): T {
  try {
    return JSON.parse(String(raw ?? '')) as T;
  } catch {
    return fallback;
  }
}

/** One app_answers row. */
function toAnswer(r: Record<string, unknown>): ApprovedAnswer {
  return { intent: str(r.intent), text: str(r.text), actionId: Number(r.action_id), at: toMin(str(r.at_sim)) };
}

/** One row of the whole record, with the message or handover the action produced. */
function toActivity(r: Record<string, unknown>): ActivityEntry {
  return {
    id: Number(r.id),
    type: str(r.type),
    itemId: strOrNull(r.work_item_id),
    claimId: strOrNull(r.claim_id),
    claimIds: parseJson<string[]>(r.claim_ids, []),
    caseId: strOrNull(r.work_item_id),
    at: toMin(str(r.at_sim)),
    atReal: str(r.at_real),
    batchId: strOrNull(r.batch_id),
    undoes: r.undoes === null || r.undoes === undefined ? null : Number(r.undoes),
    undone: Number(r.undone) === 1,
    dataVersion: str(r.data_version),
    payload: parseJson<Record<string, unknown>>(r.payload_json, {}),
    message: r.message_id
      ? {
          id: str(r.message_id),
          channel: str(r.channel) as SentMessage['channel'],
          toParty: (strOrNull(r.to_party) ?? 'customer') as SentMessage['toParty'],
          recipient: strOrNull(r.recipient),
          subject: strOrNull(r.message_subject),
          body: str(r.message_body),
          provenance: str(r.provenance) as SentMessage['provenance'],
          answersDeadline: strOrNull(r.message_deadline),
        }
      : null,
    handover: r.handover_id
      ? {
          id: str(r.handover_id),
          toTeam: str(r.to_team) as Handover['toTeam'],
          subject: strOrNull(r.handover_subject),
          body: str(r.handover_body),
          answersDeadline: strOrNull(r.handover_deadline),
        }
      : null,
  };
}

/** The workspace rows as the domain's view. */
export function toWorkspaceView(rows: WorkspaceRows): WorkspaceView {
  return {
    dataVersion: rows.session.data_version ?? null,
    actions: rows.actions,
    lastActionAt: rows.lastActionAt ? toMin(rows.lastActionAt) : null,
    messages: rows.messages.map(toMessage),
    handovers: rows.handovers.map(toHandover),
    states: new Map(rows.states.map(toState).map((s) => [s.itemId, s])),
    links: new Map(rows.links.map((l) => [str(l.claim_id), str(l.decision) as 'confirmed' | 'rejected'])),
    texts: new Map(rows.texts.map((t) => [str(t.work_item_id), str(t.text)])),
    log: rows.log.map(toLogged),
    answers: new Map(rows.answers.map(toAnswer).map((a) => [a.intent, a])),
    activity: rows.activity.map(toActivity),
  };
}
