/**
 * Lena's work as the domain modules see it: the rows of workspace.db (SPEC 14.1, A6), read by the database
 * layer (src/db) and turned into plain values with times in wall-clock minutes. Undone rows are never here.
 */
import type { Minutes } from './time';

/** A message Lena sent (simulated) or a call she logged (`channel === 'call'`). */
export interface SentMessage {
  id: string;
  actionId: number;
  itemId: string;
  claimId: string;
  channel: 'app' | 'email' | 'whatsapp' | 'sms' | 'call';
  /** Who it went to; only a message to the customer answers the customer (R7). */
  toParty: 'customer' | 'lawyer' | 'workshop' | 'assessor' | 'other';
  at: Minutes;
  recipient: string | null;
  body: string;
  provenance: 'template' | 'claude' | 'ai_draft_edited' | 'lena';
  /** The live check at the moment of sending: block flags left and [[LENA]] slots still open. */
  blockFlags: string[];
  openSlots: number;
  /** The deadline kind this message meets, if Lena named one. */
  answersDeadline: string | null;
}

/** A handover to the Personenschaden team, a workshop, the team lead or Dekra. */
export interface Handover {
  id: string;
  actionId: number;
  itemId: string;
  toTeam: 'personenschaden' | 'workshop' | 'team_lead' | 'dekra';
  at: Minutes;
  body: string;
  answersDeadline: string | null;
}

export type ItemStateName = 'open' | 'handled' | 'handed_over' | 'on_hold' | 'closed';

/** The state Lena set on a case (on hold, closed, checked …). */
export interface ItemState {
  itemId: string;
  state: ItemStateName;
  holdUntil: Minutes | null;
  reason: string | null;
  at: Minutes;
}

/** One action of Lena's log that still stands (undo actions themselves are not listed). */
export interface LoggedAction {
  id: number;
  type: string;
  itemId: string;
  claimId: string;
  at: Minutes;
  atReal: string;
  batchId: string | null;
  payload: Record<string, unknown>;
}

/** An answer Lena approved once for a question type (D6): it fills every open slot with this key (P4). */
export interface ApprovedAnswer {
  intent: string;
  text: string;
  actionId: number;
  at: Minutes;
}

/**
 * One row of the whole record (Activity, 14.6): every action, also the undone ones and the undo actions, with the
 * message or handover it produced.
 */
export interface ActivityEntry {
  id: number;
  type: string;
  /** The work item the action was recorded on; null for an approved answer. */
  itemId: string | null;
  claimId: string | null;
  /** Every claim of the case at the time (I18): finds the case again after new data. */
  claimIds: string[];
  /** The case the action belongs to in this data (its own, or the one that now holds its claims), or null. */
  caseId: string | null;
  at: Minutes;
  atReal: string;
  batchId: string | null;
  /** For an undo: the action it undid. */
  undoes: number | null;
  /** The action was undone later (it stays in the record). */
  undone: boolean;
  dataVersion: string;
  payload: Record<string, unknown>;
  message: {
    id: string;
    channel: SentMessage['channel'];
    toParty: SentMessage['toParty'];
    recipient: string | null;
    subject: string | null;
    body: string;
    provenance: SentMessage['provenance'];
    answersDeadline: string | null;
  } | null;
  handover: { id: string; toTeam: Handover['toTeam']; subject: string | null; body: string; answersDeadline: string | null } | null;
}

/** Everything the screens need from workspace.db, as one immutable snapshot. */
export interface WorkspaceView {
  /** The data version the workspace was started on (app_session). */
  dataVersion: string | null;
  /** Actions that still stand (undo actions not counted). */
  actions: number;
  /** The simulated time of Lena's latest action: the clock can't move back behind it (I18). */
  lastActionAt: Minutes | null;
  messages: SentMessage[];
  handovers: Handover[];
  states: Map<string, ItemState>;
  /** Policy link decisions by claim id (D-11). */
  links: Map<string, 'confirmed' | 'rejected'>;
  /** Lena's current text per case while she edits (app_texts). */
  texts: Map<string, string>;
  /** The actions that still stand, oldest first. */
  log: LoggedAction[];
  /** Approved answers by question type (D6). */
  answers: Map<string, ApprovedAnswer>;
  /** The whole record, oldest first: undone actions and undo actions included (Activity). */
  activity: ActivityEntry[];
}

/** A workspace with nothing in it: the morning before Lena starts. */
export const EMPTY_WORKSPACE: WorkspaceView = {
  dataVersion: null,
  actions: 0,
  lastActionAt: null,
  messages: [],
  handovers: [],
  states: new Map(),
  links: new Map(),
  texts: new Map(),
  log: [],
  answers: new Map(),
  activity: [],
};
