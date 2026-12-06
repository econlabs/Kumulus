-- workspace.db (SPEC I3, appendix A6): everything Lena does in the app, written only by the app.
-- This file is the contract between the app (which creates and writes the file) and the pipeline (which reads
-- it back with --workspace, P18). The app imports this file as it is, so both always use the same tables.
-- Never written by the app: the Excel files, kumulus.db, raw_*, tool_*.
--
-- Times: at_sim / sent_at_sim / updated_at_sim / hold_until are simulated wall-clock times ('2026-07-14T09:30',
-- Europe/Berlin, no offset), the clock Lena sets in the app. at_real is the real time of the click (ISO, offset).

-- The session: schema = 1, data_version (the data the work was done on), created_at, clock_offset_min.
CREATE TABLE IF NOT EXISTS app_session (key TEXT PRIMARY KEY, value TEXT NOT NULL);

-- Append-only log of every action; the state of a case is derived from it.
-- payload_json by type: split {"reason": ...} (claim_id = the claim that is not the same damage),
-- hold {"until": ..., "reason": ...}, close {"reason": ...}, others free (shown in Activity).
CREATE TABLE IF NOT EXISTS app_actions (
  id           INTEGER PRIMARY KEY,
  at_sim       TEXT NOT NULL,
  at_real      TEXT NOT NULL,
  type         TEXT NOT NULL CHECK (type IN ('send_reply','send_internal','log_call','approve_answer',
                 'confirm_link','reject_link','split','hold','close','reopen','checked','discard_ai_draft',
                 'edit_text','undo')),
  work_item_id TEXT, claim_id TEXT, batch_id TEXT,
  claim_ids    TEXT NOT NULL DEFAULT '[]',       -- every claim of the case (I18): re-attaches after new data
  undoes       INTEGER REFERENCES app_actions(id),
  undone       INTEGER NOT NULL DEFAULT 0,
  data_version TEXT NOT NULL,
  payload_json TEXT NOT NULL DEFAULT '{}'
);

-- What Lena sent (simulated) and the calls she logged. A message to the customer answers the customer (R7);
-- a message to anyone else (the lawyer, I10) counts only for the deadline it names (rules.json "workspace").
CREATE TABLE IF NOT EXISTS app_messages (
  id TEXT PRIMARY KEY,                           -- APP-MSG-0001
  action_id INTEGER NOT NULL REFERENCES app_actions(id),
  work_item_id TEXT NOT NULL, claim_id TEXT NOT NULL,
  channel TEXT NOT NULL,                         -- app | email | whatsapp | sms | call
  to_party TEXT NOT NULL DEFAULT 'customer',     -- customer | lawyer | workshop | assessor | other
  recipient TEXT, subject TEXT, body TEXT NOT NULL,
  provenance TEXT NOT NULL,                      -- template | claude | ai_draft_edited | lena
  answers_deadline TEXT,                         -- the deadline kind this message meets, if any
  check_json TEXT NOT NULL, sent_at_sim TEXT NOT NULL, undone INTEGER NOT NULL DEFAULT 0
);

-- Handovers: to the Personenschaden team, a workshop, the team lead or Dekra; the deadline each one answers.
CREATE TABLE IF NOT EXISTS app_internal (
  id TEXT PRIMARY KEY,                           -- APP-INT-0001
  action_id INTEGER NOT NULL REFERENCES app_actions(id),
  work_item_id TEXT NOT NULL,
  to_team TEXT NOT NULL,                         -- personenschaden | workshop | team_lead | dekra
  subject TEXT, body TEXT NOT NULL,
  answers_deadline TEXT,                         -- the deadline kind this handover meets, if any
  sent_at_sim TEXT NOT NULL, undone INTEGER NOT NULL DEFAULT 0
);

-- The current state of each case Lena touched (kept in step with the log in the same transaction).
CREATE TABLE IF NOT EXISTS app_item_state (
  work_item_id TEXT PRIMARY KEY,
  state TEXT NOT NULL CHECK (state IN ('open','handled','handed_over','on_hold','closed')),
  hold_until TEXT, reason TEXT,
  action_id INTEGER REFERENCES app_actions(id), updated_at_sim TEXT NOT NULL,
  -- a hold always has a date and a reason (I18): nothing disappears silently
  CHECK (state <> 'on_hold' OR (hold_until IS NOT NULL AND reason IS NOT NULL))
);

-- Lena's decision on a policy link the tool found by one identifier only (D-11).
CREATE TABLE IF NOT EXISTS app_link_decisions (
  claim_id TEXT PRIMARY KEY, policy_id TEXT,
  decision TEXT NOT NULL CHECK (decision IN ('confirmed','rejected')),
  action_id INTEGER REFERENCES app_actions(id)
);

-- Answers Lena approved once for a question type (answer once, D6).
CREATE TABLE IF NOT EXISTS app_answers (
  intent TEXT PRIMARY KEY, text TEXT NOT NULL, action_id INTEGER REFERENCES app_actions(id)
);

-- Lena's current text per case while she edits (autosaved).
CREATE TABLE IF NOT EXISTS app_texts (
  work_item_id TEXT PRIMARY KEY, text TEXT NOT NULL, updated_at_real TEXT NOT NULL
);
