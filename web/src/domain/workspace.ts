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
};
