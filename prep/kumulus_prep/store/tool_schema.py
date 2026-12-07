"""SQL schema of the derived layer: the tool_* tables and the views that check nothing stays open.

The tables are dropped and recreated on every run (the pipeline is deterministic, so a rebuild gives the
same rows). Foreign keys point into the raw layer, so ``PRAGMA foreign_key_check`` proves that every
derived row belongs to a real claim, message, draft or policy.
"""

# The AI reading of the inbound texts (SPEC P17): one row per text, one row per stated parameter, and the
# comparison with the rule-based detectors.
READING_SCHEMA = """
DROP VIEW IF EXISTS v_unread_texts;
DROP TABLE IF EXISTS tool_reading_comparison; DROP TABLE IF EXISTS tool_message_readings;
DROP TABLE IF EXISTS tool_text_units;
-- Every inbound text (message with text, call transcript) and whether it has a valid reading.
CREATE TABLE tool_text_units (
    source TEXT NOT NULL, id TEXT NOT NULL, claim_id TEXT, at TEXT, text_sha256 TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('read', 'invalid', 'unread')), file TEXT, problem TEXT,
    PRIMARY KEY (source, id));
-- What a valid reading states, one row per parameter (questions, deadlines and amounts one row per entry).
CREATE TABLE tool_message_readings (
    source TEXT NOT NULL, id TEXT NOT NULL, param TEXT NOT NULL, value TEXT NOT NULL, quote TEXT NOT NULL,
    FOREIGN KEY (source, id) REFERENCES tool_text_units (source, id));
-- Per text and parameter: found by the rules, by the reading, or by both.
CREATE TABLE tool_reading_comparison (
    text TEXT NOT NULL, claim_id TEXT, param TEXT NOT NULL, rules INTEGER NOT NULL, ai INTEGER NOT NULL,
    rules_evidence TEXT, ai_quote TEXT);
CREATE VIEW v_unread_texts AS SELECT * FROM tool_text_units WHERE status <> 'read';
"""

# The pipeline's results: links, work items, deadlines, draft checks and the handbook ledger.
RESULTS_SCHEMA = """
DROP VIEW IF EXISTS v_claim_overview; DROP VIEW IF EXISTS v_open_links; DROP VIEW IF EXISTS v_unlinked_messages;
DROP VIEW IF EXISTS v_policies_with_several_events;
DROP TABLE IF EXISTS tool_case_facts;
DROP TABLE IF EXISTS tool_rule_checks; DROP TABLE IF EXISTS tool_deadlines; DROP TABLE IF EXISTS tool_draft_checks;
DROP TABLE IF EXISTS tool_work_item_claims; DROP TABLE IF EXISTS tool_work_items; DROP TABLE IF EXISTS tool_message_links;
DROP TABLE IF EXISTS tool_policy_links; DROP TABLE IF EXISTS tool_run; DROP TABLE IF EXISTS tool_joins;
DROP TABLE IF EXISTS tool_consistency;

-- The run's meta data (snapshot, versions, source files ...), one key per row.
CREATE TABLE tool_run (key TEXT PRIMARY KEY, value TEXT);

-- How each claim found its policy: from the export, matched by the tool (with score and evidence), or not at all.
CREATE TABLE tool_policy_links (
    claim_id TEXT PRIMARY KEY REFERENCES raw_claims(claim_id),
    policy_id TEXT REFERENCES raw_policies(policy_id),
    method TEXT NOT NULL CHECK (method IN ('export', 'matched', 'unresolved')),
    confidence TEXT, score INTEGER, evidence_json TEXT, notes_json TEXT, runner_up_json TEXT,
    plate_reported TEXT, plate_policy TEXT);

-- Messages without a claim in the export, and the claim the tool linked them to.
CREATE TABLE tool_message_links (
    message_id TEXT PRIMARY KEY REFERENCES raw_messages(message_id),
    claim_id TEXT REFERENCES raw_claims(claim_id),
    method TEXT, via_noreply INTEGER, sent_at TEXT, sender TEXT, notes_json TEXT);

-- Every join of the run (P12, P13): policy links, message links, merges and call links, with their status.
CREATE TABLE tool_joins (
    kind TEXT NOT NULL CHECK (kind IN ('policy_link', 'message_link', 'merge', 'call_link')),
    from_id TEXT NOT NULL, to_id TEXT, method TEXT, score INTEGER, confidence TEXT, points TEXT,
    runner_up TEXT, status TEXT NOT NULL CHECK (status IN ('confirmed', 'needs confirmation', 'open')),
    detail_json TEXT);

-- One row per work item (a damage event; duplicates merged): lane, rank, next deadline, why.
CREATE TABLE tool_work_items (
    work_item_id TEXT PRIMARY KEY REFERENCES raw_claims(claim_id),
    policy_id TEXT REFERENCES raw_policies(policy_id),
    storm INTEGER NOT NULL, event_type TEXT, lane TEXT NOT NULL, sub_lane TEXT, rank INTEGER NOT NULL,
    attention INTEGER, next_due_at TEXT, next_due_rule TEXT, headline TEXT, coverage_line TEXT,
    reasons_json TEXT, tags_json TEXT);

-- Which claims belong to which work item: the kept (older) claim and the merged duplicates (R4).
CREATE TABLE tool_work_item_claims (
    claim_id TEXT PRIMARY KEY REFERENCES raw_claims(claim_id),
    work_item_id TEXT NOT NULL REFERENCES tool_work_items(work_item_id),
    role TEXT NOT NULL CHECK (role IN ('kept', 'merged')), duplicate_reason TEXT);

-- Every deadline of every work item, with its rule, the state at the snapshot and where it comes from (P11).
CREATE TABLE tool_deadlines (
    id INTEGER PRIMARY KEY,
    work_item_id TEXT NOT NULL REFERENCES tool_work_items(work_item_id),
    claim_id TEXT REFERENCES raw_claims(claim_id),
    kind TEXT NOT NULL, rule TEXT, due_at TEXT NOT NULL, hard INTEGER NOT NULL, state_at_snapshot TEXT,
    title TEXT, detail TEXT, message_id TEXT REFERENCES raw_messages(message_id),
    source_type TEXT NOT NULL CHECK (source_type IN ('computed', 'text', 'mixed')), source_from TEXT NOT NULL,
    quote TEXT, why TEXT NOT NULL);

-- Plausibility checks between sources (P14): every comparison that is not simply "ok".
CREATE TABLE tool_consistency (
    work_item_id TEXT NOT NULL REFERENCES tool_work_items(work_item_id),
    check_no INTEGER NOT NULL, name TEXT NOT NULL, field TEXT, a TEXT, b TEXT,
    result TEXT NOT NULL CHECK (result IN ('info', 'conflict')), why TEXT NOT NULL);

-- The check of every AI draft against the handbook: verdict and flags.
CREATE TABLE tool_draft_checks (
    draft_id TEXT PRIMARY KEY REFERENCES raw_ai_drafts(draft_id),
    work_item_id TEXT NOT NULL REFERENCES tool_work_items(work_item_id),
    verdict TEXT NOT NULL, category TEXT, flags_json TEXT NOT NULL);

-- The handbook ledger (SPEC P15): every rule evaluated for every work item.
CREATE TABLE tool_rule_checks (
    work_item_id TEXT NOT NULL REFERENCES tool_work_items(work_item_id),
    rule TEXT NOT NULL, applies INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('violation', 'action', 'ok', 'not_applicable')),
    case_status TEXT NOT NULL CHECK (case_status IN ('action', 'ok', 'not_applicable')), case_why TEXT,
    why TEXT NOT NULL, evidence TEXT, source TEXT, drafts_breaking_json TEXT,
    PRIMARY KEY (work_item_id, rule));

-- The case facts (SPEC I29, Stage A): what the data states about each damage event, structured, one row per
-- section (case, policy, lena, workshop, lawyer, rental, amounts, reading, mentions). Every decision of the run
-- reads these facts; the customer section is in kumulus_data.json as the work item's signals.
CREATE TABLE tool_case_facts (
    work_item_id TEXT NOT NULL REFERENCES tool_work_items(work_item_id),
    section TEXT NOT NULL, facts_json TEXT,
    PRIMARY KEY (work_item_id, section));

-- One row per claim: its policy link, its work item, lane and next deadline.
CREATE VIEW v_claim_overview AS
SELECT c.claim_id, c.opened_at, c.channel, c.event_type, c.status,
       l.policy_id, l.method AS link_method, l.confidence AS link_confidence, l.score AS link_score,
       wc.work_item_id, wc.role, w.lane, w.next_due_at, w.next_due_rule
FROM raw_claims c
LEFT JOIN tool_policy_links l ON l.claim_id = c.claim_id
LEFT JOIN tool_work_item_claims wc ON wc.claim_id = c.claim_id
LEFT JOIN tool_work_items w ON w.work_item_id = wc.work_item_id;

-- Policy links a person still has to confirm or resolve (the same as tool_joins with status <> 'confirmed').
CREATE VIEW v_open_links AS
SELECT claim_id, method, confidence, score FROM tool_policy_links
WHERE method = 'unresolved' OR (method = 'matched' AND confidence <> 'high');

-- Messages that neither the export nor the tool could link to a claim (should be empty).
CREATE VIEW v_unlinked_messages AS
SELECT m.message_id, m.claim_id AS export_claim_id, m.sender_address, m.subject FROM raw_messages m
LEFT JOIN raw_claims c ON c.claim_id = m.claim_id
LEFT JOIN tool_message_links l ON l.message_id = m.message_id
WHERE c.claim_id IS NULL AND l.claim_id IS NULL;

-- Policies with more than one damage event (worth a look: a second event or a missed duplicate?).
CREATE VIEW v_policies_with_several_events AS
SELECT policy_id, COUNT(*) AS work_items FROM tool_work_items
WHERE policy_id IS NOT NULL GROUP BY policy_id HAVING COUNT(*) > 1;
"""

# The order matters: the reading tables are dropped and created first, as before the split.
TOOL_SCHEMA = READING_SCHEMA + RESULTS_SCHEMA
