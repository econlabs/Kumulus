/**
 * The SQL the screens run against workspace.db (with kumulus.db attached as `k`, read-only).
 * A row counts only while neither it nor its action is undone (14.1: nothing is deleted, undo marks rows).
 */

/** Lena's sent messages and logged calls, with the claim ids of their case (I18). */
export const SQL_MESSAGES = `
  SELECT m.*, a.claim_ids AS action_claim_ids FROM app_messages m JOIN app_actions a ON a.id = m.action_id
  WHERE m.undone = 0 AND a.undone = 0 ORDER BY m.sent_at_sim, m.id`;

/** Her handovers. */
export const SQL_HANDOVERS = `
  SELECT h.*, a.claim_ids AS action_claim_ids FROM app_internal h JOIN app_actions a ON a.id = h.action_id
  WHERE h.undone = 0 AND a.undone = 0 ORDER BY h.sent_at_sim, h.id`;

/** The state she set on each case she touched. */
export const SQL_STATES = `
  SELECT s.* FROM app_item_state s JOIN app_actions a ON a.id = s.action_id WHERE a.undone = 0`;

/** Her policy link decisions (D-11). */
export const SQL_LINKS = `
  SELECT l.*, a.at_sim FROM app_link_decisions l JOIN app_actions a ON a.id = l.action_id WHERE a.undone = 0`;

/** Lena's current texts (autosaved while she edits). */
export const SQL_TEXTS = `SELECT work_item_id, text FROM app_texts`;

/** The log: every action that still stands, oldest first (undo actions are not listed). */
export const SQL_LOG = `
  SELECT id, type, work_item_id, claim_id, at_sim, at_real, batch_id, payload_json FROM app_actions
  WHERE undone = 0 AND type <> 'undo' ORDER BY id`;

/** Actions that still stand, and the simulated time of the latest one (the clock can't go back behind it, I18). */
export const SQL_ACTION_COUNT = `SELECT count(*) FROM app_actions WHERE undone = 0 AND type <> 'undo'`;
export const SQL_LAST_ACTION = `SELECT max(at_sim) FROM app_actions WHERE undone = 0 AND type <> 'undo'`;

/** The imported messages plus Lena's sent ones, for the case history (SPEC 14.2). Needs kumulus.db as `k`. */
export const SQL_VIEW_MESSAGES_ALL = `
  CREATE TEMP VIEW IF NOT EXISTS v_messages_all AS
    SELECT message_id AS id, claim_id, sent_at, channel, direction, author, body, 'export' AS source FROM k.raw_messages
    UNION ALL
    SELECT id, claim_id, sent_at_sim, channel, 'outbound', 'Lena Huber', body, 'lena' FROM main.app_messages WHERE undone = 0`;
