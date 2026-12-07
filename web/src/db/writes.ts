/**
 * Recording Lena's work in workspace.db (SPEC 14.1, A6): every action is one app_actions row plus its own rows,
 * written in one transaction. Undo never deletes the log: it marks the action and its rows undone, appends an
 * 'undo' action, and recomputes the derived state (app_item_state, app_link_decisions) from what still stands.
 *
 * These functions take an open connection, so they run the same in the worker and in the tests (Node, in memory).
 */
import type { ActionRow, NewAction } from './actions';

/** The part of the SQLite oo1 connection these functions use. */
export interface Connection {
  exec(opts: { sql: string; bind?: (string | number | null)[] }): unknown;
  exec(sql: string): unknown;
  selectValue(sql: string, bind?: (string | number | null)[]): unknown;
  selectObjects(sql: string, bind?: (string | number | null)[]): Record<string, unknown>[];
  transaction<T>(fn: (db: unknown) => T): T;
}

/** Action types that set the state of a case (app_item_state). */
const STATE_ACTIONS = ['hold', 'close', 'reopen', 'checked'] as const;
/** The state each of them sets ('checked' = "Checked, nothing to do" counts as handled). */
const STATE_OF: Record<(typeof STATE_ACTIONS)[number], string> = { hold: 'on_hold', close: 'closed', reopen: 'open', checked: 'handled' };

/** The payload kept with the action for Activity (the parts that have no table of their own). */
function payloadOf(a: NewAction): Record<string, unknown> {
  switch (a.type) {
    case 'split':
      return { reason: a.reason };
    case 'hold':
      return { until: a.until, reason: a.reason };
    case 'close':
      return { reason: a.reason };
    case 'discard_ai_draft':
      return { draft_id: a.draftId };
    case 'confirm_link':
    case 'reject_link':
      return { policy_id: a.policyId };
    case 'approve_answer':
      return { intent: a.intent, text: a.text };
    default:
      return {};
  }
}

/** The next readable id of a table ('APP-MSG-0007'); rows are never deleted, so the count is safe. */
function nextId(db: Connection, table: 'app_messages' | 'app_internal', prefix: string): string {
  const n = Number(db.selectValue(`SELECT count(*) FROM ${table}`)) + 1;
  return `${prefix}-${String(n).padStart(4, '0')}`;
}

/** The fields of the 'undo' action that marks another one undone. */
interface UndoRecord {
  type: 'undo';
  itemId: string | null;
  claimId: string | null;
  claimIds: string[];
  atSim: string;
  dataVersion: string;
  batchId?: null;
}

/** Insert the app_actions row; returns its id. */
function insertAction(db: Connection, a: NewAction | UndoRecord, atReal: string, undoes: number | null): number {
  db.exec({
    sql: `INSERT INTO app_actions (at_sim, at_real, type, work_item_id, claim_id, batch_id, claim_ids, undoes, data_version, payload_json)
          VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
    bind: [
      a.atSim, atReal, a.type, a.itemId, a.claimId ?? a.itemId, a.batchId ?? null, JSON.stringify(a.claimIds), undoes,
      a.dataVersion, JSON.stringify('type' in a && a.type !== 'undo' ? payloadOf(a as NewAction) : {}),
    ],
  });
  return Number(db.selectValue('SELECT last_insert_rowid()'));
}

/** The rows an action produces besides its app_actions row. */
function insertRows(db: Connection, a: NewAction, actionId: number): void {
  switch (a.type) {
    case 'send_reply':
    case 'log_call': {
      const m = a.message;
      db.exec({
        sql: `INSERT INTO app_messages (id, action_id, work_item_id, claim_id, channel, to_party, recipient, subject, body,
                provenance, answers_deadline, check_json, sent_at_sim) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
        bind: [
          nextId(db, 'app_messages', 'APP-MSG'), actionId, a.itemId, a.claimId ?? a.itemId, m.channel, m.toParty, m.recipient,
          m.subject, m.body, m.provenance, m.answersDeadline ?? null, JSON.stringify(m.check), a.atSim,
        ],
      });
      return;
    }
    case 'send_internal': {
      const h = a.handover;
      db.exec({
        sql: `INSERT INTO app_internal (id, action_id, work_item_id, to_team, subject, body, answers_deadline, sent_at_sim)
              VALUES (?, ?, ?, ?, ?, ?, ?, ?)`,
        bind: [nextId(db, 'app_internal', 'APP-INT'), actionId, a.itemId, h.toTeam, h.subject, h.body, h.answersDeadline, a.atSim],
      });
      return;
    }
    case 'confirm_link':
    case 'reject_link':
      db.exec({
        sql: `INSERT OR REPLACE INTO app_link_decisions (claim_id, policy_id, decision, action_id) VALUES (?, ?, ?, ?)`,
        bind: [a.claimId ?? a.itemId, a.policyId, a.type === 'confirm_link' ? 'confirmed' : 'rejected', actionId],
      });
      return;
    case 'hold':
    case 'close':
    case 'reopen':
    case 'checked':
      db.exec({
        sql: `INSERT OR REPLACE INTO app_item_state (work_item_id, state, hold_until, reason, action_id, updated_at_sim)
              VALUES (?, ?, ?, ?, ?, ?)`,
        bind: [
          a.itemId, STATE_OF[a.type], a.type === 'hold' ? a.until : null,
          a.type === 'hold' ? a.reason : a.type === 'close' ? a.reason : null, actionId, a.atSim,
        ],
      });
      return;
    case 'approve_answer':
      // One answer per question type: a newer approval replaces the text (undo brings the earlier one back).
      db.exec({ sql: 'INSERT OR REPLACE INTO app_answers (intent, text, action_id) VALUES (?, ?, ?)', bind: [a.intent, a.text, actionId] });
      return;
    case 'split':
    case 'discard_ai_draft':
      return; // the action row carries everything (payload)
  }
}

/** Record several actions in one transaction (a batch approval shares one batch_id). */
export function writeActions(db: Connection, actions: NewAction[], atReal: string): ActionRow[] {
  return db.transaction(() =>
    actions.map((a) => {
      const id = insertAction(db, a, atReal, null);
      insertRows(db, a, id);
      return { id, type: a.type, itemId: a.itemId, atSim: a.atSim, atReal, batchId: a.batchId ?? null };
    }),
  );
}

/** Recompute the state of a case from the state actions that still stand. */
function recomputeState(db: Connection, itemId: string): void {
  const last = db.selectObjects(
    `SELECT id, type, at_sim, payload_json FROM app_actions WHERE work_item_id = ? AND undone = 0
       AND type IN ('hold', 'close', 'reopen', 'checked') ORDER BY id DESC LIMIT 1`,
    [itemId],
  )[0];
  if (!last) {
    db.exec({ sql: 'DELETE FROM app_item_state WHERE work_item_id = ?', bind: [itemId] });
    return;
  }
  const payload = JSON.parse(String(last.payload_json ?? '{}')) as { until?: string; reason?: string | null };
  const type = String(last.type) as (typeof STATE_ACTIONS)[number];
  db.exec({
    sql: `INSERT OR REPLACE INTO app_item_state (work_item_id, state, hold_until, reason, action_id, updated_at_sim)
          VALUES (?, ?, ?, ?, ?, ?)`,
    bind: [itemId, STATE_OF[type], payload.until ?? null, payload.reason ?? null, Number(last.id), String(last.at_sim)],
  });
}

/** Recompute the link decision of a claim from the decisions that still stand. */
function recomputeLink(db: Connection, claimId: string): void {
  const last = db.selectObjects(
    `SELECT id, type, payload_json FROM app_actions WHERE claim_id = ? AND undone = 0
       AND type IN ('confirm_link', 'reject_link') ORDER BY id DESC LIMIT 1`,
    [claimId],
  )[0];
  if (!last) {
    db.exec({ sql: 'DELETE FROM app_link_decisions WHERE claim_id = ?', bind: [claimId] });
    return;
  }
  const payload = JSON.parse(String(last.payload_json ?? '{}')) as { policy_id?: string | null };
  db.exec({
    sql: 'INSERT OR REPLACE INTO app_link_decisions (claim_id, policy_id, decision, action_id) VALUES (?, ?, ?, ?)',
    bind: [claimId, payload.policy_id ?? null, last.type === 'confirm_link' ? 'confirmed' : 'rejected', Number(last.id)],
  });
}

/** Recompute the approved answer of a question type from the approvals that still stand. */
function recomputeAnswer(db: Connection, intent: string): void {
  const last = db
    .selectObjects(`SELECT id, payload_json FROM app_actions WHERE type = 'approve_answer' AND undone = 0 ORDER BY id DESC`)
    .map((r) => ({ id: Number(r.id), payload: JSON.parse(String(r.payload_json ?? '{}')) as { intent?: string; text?: string } }))
    .find((r) => r.payload.intent === intent);
  if (!last?.payload.text) {
    db.exec({ sql: 'DELETE FROM app_answers WHERE intent = ?', bind: [intent] });
    return;
  }
  db.exec({ sql: 'INSERT OR REPLACE INTO app_answers (intent, text, action_id) VALUES (?, ?, ?)', bind: [intent, last.payload.text, last.id] });
}

/**
 * Undo an action: mark it and its rows undone, append an 'undo' action, recompute what it changed. Throws if the
 * action doesn't exist, is already undone, or is itself an undo.
 */
export function undoAction(db: Connection, actionId: number, atSim: string, atReal: string, dataVersion: string): ActionRow {
  return db.transaction(() => {
    const target = db.selectObjects('SELECT * FROM app_actions WHERE id = ?', [actionId])[0];
    if (!target) throw new Error(`Action ${actionId} not found.`);
    if (Number(target.undone)) throw new Error(`Action ${actionId} is already undone.`);
    if (target.type === 'undo') throw new Error('An undo cannot be undone; act again instead.');
    db.exec({ sql: 'UPDATE app_actions SET undone = 1 WHERE id = ?', bind: [actionId] });
    db.exec({ sql: 'UPDATE app_messages SET undone = 1 WHERE action_id = ?', bind: [actionId] });
    db.exec({ sql: 'UPDATE app_internal SET undone = 1 WHERE action_id = ?', bind: [actionId] });
    const itemId = target.work_item_id === null ? null : String(target.work_item_id);
    const claimId = target.claim_id === null ? itemId : String(target.claim_id);
    if (itemId && (STATE_ACTIONS as readonly string[]).includes(String(target.type))) recomputeState(db, itemId);
    if (claimId && (target.type === 'confirm_link' || target.type === 'reject_link')) recomputeLink(db, claimId);
    if (target.type === 'approve_answer') {
      const payload = JSON.parse(String(target.payload_json ?? '{}')) as { intent?: string };
      if (payload.intent) recomputeAnswer(db, payload.intent);
    }
    const undo: UndoRecord = { type: 'undo', itemId, claimId, claimIds: JSON.parse(String(target.claim_ids)) as string[], atSim, dataVersion };
    const id = insertAction(db, undo, atReal, actionId);
    return { id, type: 'undo', itemId, atSim, atReal, batchId: null };
  });
}

/** Keep Lena's current text of a case while she edits (autosave; not an action of its own). */
export function saveText(db: Connection, itemId: string, text: string | null, atReal: string): void {
  if (text === null) db.exec({ sql: 'DELETE FROM app_texts WHERE work_item_id = ?', bind: [itemId] });
  else
    db.exec({
      sql: 'INSERT OR REPLACE INTO app_texts (work_item_id, text, updated_at_real) VALUES (?, ?, ?)',
      bind: [itemId, text, atReal],
    });
}
