/**
 * What the screens ask the database to record (SPEC 14.1): one action, and where it produces something, the message,
 * handover, state or decision that goes with it. Each becomes one row in app_actions plus its rows in the same
 * transaction (writes.ts), so a query never sees half an action.
 */

/** The live check of a text at the moment it was sent (stored as app_messages.check_json). */
export interface StoredCheck {
  verdict: 'ok' | 'review' | 'block';
  flags: { id: string; severity: 'block' | 'warn' | 'info' }[];
  open_slots: number;
}

/** A reply to the customer, a logged call, or a message to the lawyer. */
export interface MessagePayload {
  channel: 'app' | 'email' | 'whatsapp' | 'sms' | 'call';
  toParty: 'customer' | 'lawyer' | 'workshop' | 'assessor' | 'other';
  recipient: string | null;
  subject: string | null;
  body: string;
  provenance: 'template' | 'claude' | 'ai_draft_edited' | 'lena';
  check: StoredCheck;
  answersDeadline?: string | null;
}

/** A handover to the Personenschaden team, a workshop, the team lead or Dekra. */
export interface HandoverPayload {
  toTeam: 'personenschaden' | 'workshop' | 'team_lead' | 'dekra';
  subject: string | null;
  body: string;
  answersDeadline: string | null;
}

/** Fields every action carries. */
export interface ActionBase {
  /** The work item (its master claim id when Lena acted). */
  itemId: string;
  /** The claim the action concerns; defaults to the item. For a split, the claim that is not the same damage. */
  claimId?: string | null;
  /** Every claim of the case (I18): the action finds its case again when new data changes the kept claim. */
  claimIds: string[];
  /** The simulated time Lena set on the clock ('2026-07-14T09:30'). */
  atSim: string;
  /** Shared by the replies sent in one batch approval. */
  batchId?: string | null;
  /** The data version the work was done on. */
  dataVersion: string;
}

/** Actions on one case. */
export type CaseAction = ActionBase &
  (
    | { type: 'send_reply' | 'log_call'; message: MessagePayload }
    | { type: 'send_internal'; handover: HandoverPayload }
    | { type: 'confirm_link' | 'reject_link'; policyId: string | null }
    | { type: 'split'; reason: string }
    | { type: 'hold'; until: string; reason: string }
    | { type: 'close'; reason: string | null }
    | { type: 'checked' }
    | { type: 'reopen' }
    | { type: 'discard_ai_draft'; draftId: string }
  );

/**
 * An answer Lena approved once for a question type (D6): it belongs to no single case, so it has no work item and
 * no claims; every reply with an open slot of this type takes the text (P4).
 */
export type AnswerAction = Omit<ActionBase, 'itemId' | 'claimIds'> & {
  itemId: null;
  claimIds: [];
  type: 'approve_answer';
  /** The question type (intent id), the key of the slots it fills. */
  intent: string;
  text: string;
};

export type NewAction = CaseAction | AnswerAction;

export type ActionType = NewAction['type'];

/** An action as it was recorded. */
export interface ActionRow {
  id: number;
  type: ActionType | 'undo';
  itemId: string | null;
  atSim: string;
  atReal: string;
  batchId: string | null;
}
