/**
 * Data contract for kumulus_data.json, written by prep/kumulus_prep (schema_version 1).
 *
 * The app never changes this data. Lena's work lives in workspace.db (SPEC I3, 14.2; tables in
 * prep/kumulus_prep/workspace/schema.sql); the domain modules combine both for the simulated clock.
 */

/** Europe/Berlin wall-clock time without offset, e.g. "2026-07-14T08:00". */
export type LocalDateTime = string;
/** "2026-07-14" */
export type LocalDate = string;

export type Lane = 'today' | 'overdue' | 'review' | 'safety' | 'batch' | 'follow_up' | 'no_action';
/** Review is split in four (decision D5). Set by the pipeline (P3); derived in the app until then. */
export type SubLane = 'lawyer' | 'not_covered' | 'call' | 'questions' | 'confirm_link';
export type Cover = 'Haftpflicht' | 'Teilkasko' | 'Vollkasko';
export type Channel = 'app' | 'email' | 'whatsapp' | 'voice' | 'phone' | 'system' | 'sms';
export type ReplyChannel = 'app' | 'email' | 'whatsapp' | 'sms';
export type Severity = 'block' | 'warn' | 'info';
export type Verdict = 'block' | 'review' | 'ok';
export type PipelineDueState = 'overdue' | 'today' | 'upcoming';
export type ApprovalMode = 'fill_in' | 'batch' | 'check_and_send';
export type Recipient = 'customer' | 'workshop' | 'personenschaden_team' | 'team_lead';
export type MessageCategory =
  | 'acknowledgement' | 'document_request' | 'status_update' | 'closure'
  | 'coverage_or_amount' | 'approval' | 'other';
export type DeadlineKind =
  | 'reply_sla' | 'repair_approval' | 'personenschaden_handover'
  | 'rental_limit' | 'lawyer_response' | 'payout_promise'
  | 'text_deadline';   // I15: a deadline only the AI reading found in a text ("check it")
export type ActionType =
  | 'replace_draft' | 'link_policy' | 'send' | 'call' | 'merge' | 'discard_draft' | 'reply'
  | 'link_message' | 'fix_plate' | 'before_reply' | 'lawyer' | 'close' | 'check_payout'
  | 'repair_approval' | 'personenschaden_handover' | 'rental_limit';

export interface Flag {
  id: string;            // e.g. "COVER_STATEMENT"
  severity: Severity;
  rule: string;          // "R1" … "R7", "MOB", "Handbook", "Quality", "Autonomy"
  message: string;
  evidence: string | null;
  /** A gate about the data, not the text (LINK_UNCONFIRMED, D-11): the app lifts it when Lena acts. */
  gate?: boolean;
}

export interface CheckResult {
  verdict: Verdict;
  category: MessageCategory;
  auto_send_eligible: boolean;
  flags: Flag[];
}

export interface Deadline {
  kind: DeadlineKind;
  rule: string;          // "R7", "R3", "R2", "MOB", "R1", "Promise"
  due_at: LocalDateTime;
  hard: boolean;         // hard = a handbook deadline with consequences (R2, R3, MOB, lawyer)
  state: PipelineDueState; // as of the snapshot; the app recomputes it for the simulated clock
  countdown: string;
  title: string;
  detail: string;
  claim_id: string;
  message_id?: string;
  data?: Record<string, string | number | boolean>;
  /** P11: where the due time comes from, and one line why. */
  source: DeadlineSource;
  why: string;
}

/** P18: a deadline Lena met in the app (read back from workspace.db), and the action that met it. */
export interface MetDeadline extends Deadline {
  met_by: { id: string; at: LocalDateTime; how: string };   // "handover to personenschaden", "message to lawyer"
}

/** P18: a case Lena put on hold: it waits in follow-up until `until`, then goes back to `lane_after`. */
export interface OnHold {
  until: LocalDateTime; reason: string; since: LocalDateTime;
  lane_after: Lane; sub_lane_after: SubLane | null;
}

/** P14: one comparison of two sources for the same fact. */
export interface ConsistencyEntry {
  check: number; name: string; sources: string; field: string;
  a: string | number | null; b: string | number | null;
  result: 'ok' | 'info' | 'conflict'; why: string;
}
export interface ConsistencySummaryRow {
  check: number; name: string; sources: string; ok: number; info: number; conflict: number;
  work_items: string[]; flagged_texts?: number;
}

/** P11: computed from timestamps and a rule, a date someone wrote, or a text that triggers a rule's period. */
export interface DeadlineSource {
  type: 'computed' | 'text' | 'mixed';
  from: string;            // "claims.opened_at", "messages.MSG-10721", "claims.notes", "voice_calls.CALL-07"
  quote: string | null;
  found_by?: 'ai_reading'; // a deadline only the AI reading found (I15)
}

/** P11: a claim's next deadline (a merged duplicate shows its work item's, via_work_item). */
export interface ClaimNextDue {
  due_at: LocalDateTime; kind: DeadlineKind; rule: string; hard: boolean; why: string;
  source: DeadlineSource; via_work_item: boolean;
}

/** Entry of the top-level `deadlines` list. */
export interface QueueDeadline extends Deadline {
  work_item_id: string;
  lane: Lane;
  customer: string;
}

/** A question or intent found in a customer text, with the quote. */
export interface Quote {
  id: string;
  label: string;
  evidence: string;
  at: LocalDateTime;
}

export interface Docs {
  photos: number;
  police_ref: string | null;
  assessor_report: string | null;
  cost_estimate: string | null;
  invoice: string | null;
  police_report: string | null;
  sketch: string | null;
  game_certificate: string | null;
  lawyer_letter: string | null;
}

export interface Signals {
  damage_summary: string;
  glass_broken: boolean;
  glass_evidence: string | null;
  glass_partial: boolean;
  glass_partial_evidence: string | null;
  water_inside: boolean;
  water_evidence: string | null;
  intake_conflict: string | null;
  drivable: 'yes' | 'no' | 'unknown' | null;
  must_not_drive: boolean;
  glass_repaired: boolean;
  injury: boolean;
  injury_evidence: string | null;
  injury_message: string | null;
  injury_reported_at: LocalDateTime | null;
  police_involved: boolean;
  docs: Docs;
  location_given: boolean;
  vulnerable: string | null;
  callback_requested: boolean;
  frustration: number;
  frustration_evidence: string[];
  reported_before: boolean;
  needs_car: string[];
  customer_dates: { date: LocalDate; label: string; evidence: string }[];
  intents: Quote[];
  full_cover_belief: boolean;
  leased: boolean;
  company_car: boolean;
  business_use: boolean;
  items_inside: string | null;
  first_inbound_at: LocalDateTime | null;
  last_inbound_at: LocalDateTime | null;
  last_outbound: { at: LocalDateTime; channel: Channel; body: string; read_at: LocalDateTime | null } | null;
  unanswered_since: LocalDateTime | null;
  unanswered_count: number;
  open_asks: string[];   // e.g. "asks_police_ref": Lena asked, customer hasn't answered
  thanks_only: boolean;
  no_reply_needed: boolean;
  channels: Channel[];
  reading?: SignalReading;   // P17: how the AI reading changed these signals
}

/** P17: AI reading of one inbound text (message or call transcript). Values per rules.json "reading". */
export interface ReadingParam { value: string; quote: string }
export interface Reading {
  status: 'read' | 'invalid' | 'unread';
  params?: Partial<Record<string, ReadingParam>> & { questions?: { type: string; quote: string }[] };
  file?: string;      // readings file it came from
  problem?: string;   // why it is invalid (quote not in the text, text changed, value not allowed ...)
}
export interface ReadingDisagreement {
  text: string; claim_id: string | null; param: string;
  rules: boolean; ai: boolean; rules_evidence: string | null; ai_quote: string | null;
}
export interface SignalReading {
  texts: number;
  read: number;
  unread: string[];          // "message:MSG-…" / "call:CALL-…": keeps the item out of the batch
  added_by_ai: string[];     // findings the rules missed, e.g. "glass_broken", "question:status"
  disagreements: ReadingDisagreement[];
}

export interface CoverageCheck {
  event_type: string;
  required_cover: Cover;
  coverage: Cover;
  covers_event: boolean;
  deductible: number | null;
  deductible_kind: string | null;
  mobility_cover: 'yes' | 'no';
}

export interface Customer {
  name: string;
  title: string;
  phone: string;
  email: string;
  contact: string;
  reported_names: string[];
}

export interface Policy {
  policy_id: string;
  holder_name: string;
  holder_title: string;
  holder_email: string;
  holder_phone: string;
  plate: string;
  vehicle: string;
  vehicle_year: number;
  coverage: Cover;
  deductible_teilkasko_eur: number;
  deductible_vollkasko_eur: number;
  mobility_cover: 'yes' | 'no';
  policy_start: LocalDate;
}

export interface PolicyMatch {
  policy_id: string | null;
  method: 'export' | 'matched' | 'unresolved';
  confidence: 'high' | 'medium' | 'low' | null;
  score: number;
  evidence: string[];
  notes: string[];
  runner_up: { policy_id: string; score: number } | null;
  plate_discrepancy: { reported: string; policy: string } | null;
  /** P12: points per identifier that matched, e.g. plate +4 ("M-JG 8991" vs "M-JK 8991", one character differs). */
  points: { identifier: string; on_claim: string; on_policy: string | null; points: number; note: string | null }[];
  rule: string;   // the confidence rule in words
}

/** P12, P13: every join of the run with its status. */
export type JoinStatus = 'confirmed' | 'needs confirmation' | 'open';
export interface Joins {
  policy_links: { kind: 'policy_link'; from: string; to: string | null; channel: string; method: PolicyMatch['method'];
    score: number; confidence: PolicyMatch['confidence']; points: PolicyMatch['points']; points_text: string;
    runner_up: PolicyMatch['runner_up']; notes: string[]; status: JoinStatus }[];
  message_links: { kind: 'message_link'; from: string; to: string | null; method: string | null;
    methods: { method: string; claim_id: string | null; candidates?: string[] }[]; methods_agree: boolean | null;
    sender: string; sent_at: LocalDateTime; notes: string[]; status: JoinStatus }[];
  merges: { kind: 'merge'; from: string; to: string; method: string; policy_id: string; event_date: string;
    kept_channel: string; kept_opened_at: LocalDateTime; merged_channel: string; merged_opened_at: LocalDateTime;
    same_event_type: boolean; why_kept: string; status: JoinStatus }[];
  call_links: { kind: 'call_link'; from: string; to: string | null; method: 'claim_id';
    checks: Record<'name' | 'plate' | 'phone' | 'damage' | 'policy_no' | 'location', string>; status: JoinStatus }[];
}

export interface AiDraft {
  draft_id: string;
  claim_id: string;
  reply_channel: ReplyChannel;
  created_at: LocalDateTime;
  text: string;
  flags: Flag[];
  verdict: Verdict;
  category: MessageCategory;
  auto_send_eligible: boolean;
}

export type MessageOrigin = 'template' | 'resend_of_lena_message' | 'claude';

export interface SuggestedMessage {
  to: Recipient;
  channel: string;
  recipient: string;
  subject: string | null;
  /** Contains [[LENA: …]] slots where Lena must decide; question slots carry their type: [[LENA#flat_amount: …]] (P4). */
  text: string;
  placeholders: string[];
  /** P4: the slots of the text in order; key = question type, or null for any other decision. */
  slots: { key: string | null; prompt: string }[];
  before_sending: string[];
  needs_lena: boolean;
  basis: string[];
  internal: boolean;
  check: CheckResult | null;     // null for internal handover messages
  approval_mode?: ApprovalMode;  // missing for internal handover messages
  origin?: MessageOrigin;        // missing = template
  handbook_gap?: boolean;        // P5: Claude text answers something the handbook does not settle
  input_hash?: string;           // P5: hash of the context the Claude text was written from
  template_text?: string;        // P5: the template a Claude text replaced
}

/** P15: one entry per handbook rule, for every work item. */
export type RuleId = 'COVER' | 'DEDUCTIBLE' | 'ITEMS' | 'MOB' | 'R1' | 'R2' | 'R3' | 'R4' | 'R5' | 'R6' | 'R7';
export interface RuleCheck {
  rule: RuleId;
  title: string;
  applies: boolean;
  /** With the pending AI drafts: a draft that breaks the rule makes it a violation. */
  status: 'violation' | 'action' | 'ok' | 'not_applicable';
  why: string;
  evidence: string | null;
  source: string | null;
  drafts_breaking: string[];   // pending AI drafts with a block flag against this rule
  /** I31: the rule's own result for the case, without the AI drafts (the case view shows these). */
  case_status: 'action' | 'ok' | 'not_applicable';
  case_why: string;
}

export interface WorkAction {
  type: ActionType;
  rule: string | null;
  text: string;
  due_at?: LocalDateTime;
}

export interface Attachment { name: string; type: string; size_kb: number }

export interface MessageEvent {
  kind: 'message';
  id: string;
  claim_id: string;
  at: LocalDateTime;
  channel: Channel;
  direction: 'inbound' | 'outbound';
  author: string;
  sender: string;
  recipient: string;
  subject: string | null;
  body: string;
  read_at: LocalDateTime | null;
  linked_by_tool: boolean;
  link_method: string;
  attachments: Attachment[];
  reading?: Reading;   // P17, inbound messages with text
}

export interface DraftEvent {
  kind: 'draft';
  id: string;
  claim_id: string;
  at: LocalDateTime;
  status: 'pending' | 'sent_unchanged' | 'edited' | 'discarded';
  reply_channel: ReplyChannel;
  text: string;
  sent_text: string | null;
  sent_at: LocalDateTime | null;
  handled_by: string | null;
  in_reply_to: string | null;
  check?: CheckResult;
}

export interface CallEvent {
  kind: 'call';
  id: string;
  claim_id: string;
  at: LocalDateTime;
  duration_s: number;
  caller_phone: string;
  captured: { name: string; plate: string; policy_id: string | null; location: string; damage: string };
  transcript: { t: number; speaker: string; text: string }[];
  reading?: Reading;   // P17
}

export type TimelineEvent = MessageEvent | DraftEvent | CallEvent;

export interface WorkItem {
  id: string;                    // = master claim id
  rank: number;                  // pipeline order (1 = first)
  master_claim_id: string;
  claim_ids: string[];
  duplicate_claim_ids: string[];
  duplicate_reason: string | null;
  split_note: string | null;             // P18: Lena split this claim from a merged case ("not the same damage")
  storm: boolean;
  event_type: string;
  event_date: LocalDate;
  opened_at: LocalDateTime;
  member_channels: Channel[];
  statuses: Record<string, string>;      // claim_id -> status
  master_claim_status: string;
  location: string;                      // "Street, District"
  district: string | null;               // P13: the district under its canonical name ("Messestadt Riem" -> "Riem")
  coverage_check: CoverageCheck;
  reply_channel: ReplyChannel;
  signals: Signals;
  deadlines: Deadline[];
  deadlines_met: MetDeadline[];     // P18: deadlines Lena met by a handover or a message (from workspace.db)
  on_hold: OnHold | null;           // P18: the hold that applies at the snapshot
  closed: { at: LocalDateTime; reason: string | null } | null;   // P18: closed by Lena, no message since
  next_due: Deadline | null;        // earliest open deadline (review point 2: an overdue one is never hidden)
  next_hard_due?: Deadline | null;  // earliest hard deadline; step 1 is ordered by it
  lane: Lane;
  lane_label: string;
  sub_lane: SubLane | null;              // P3: review sub-step 5a-5e, null outside review
  /** P14: comparisons between sources that are not simply ok (info or conflict). */
  consistency: ConsistencyEntry[];
  consistency_counts: Record<string, [number, number, number]>;   // check -> [ok, info, conflict]
  sub_lane_label: string | null;
  unconfirmed_links: string[];           // P10: claims whose policy link Lena must confirm first (D-11)
  reasons: string[];
  open_questions: Quote[];
  customer: Customer;
  headline: string;
  coverage_line: string;
  tags: string[];
  actions: WorkAction[];
  ai_drafts: AiDraft[];
  suggested_messages: SuggestedMessage[];
  /** I18: for a case with a link to confirm, the reply if Lena rejects the link (asks for the policy number). */
  link_rejected_reply: SuggestedMessage | null;
  auto_send_eligible: boolean;
  attention: number;
  policy_matches: Record<string, PolicyMatch>; // claim_id -> match
  policy: Policy;
  timeline: TimelineEvent[];
  /** I29: the case facts the pipeline decided on (Stage A), without the parts the item carries elsewhere. */
  facts: CaseFacts;
  rule_checks: RuleCheck[];              // P15
}

/** A statement found in a text: the message it is in and the words that state it. */
export interface Statement {
  message_id: string;
  sent_at: LocalDateTime;
  quote: string;
}

/**
 * I29: the case facts of one damage event, as the pipeline's Stage A structured them from the export. Every
 * decision of the pipeline (deadlines, lane, checks, handbook ledger) reads these facts and nothing else.
 * The customer section is the item's ``signals``, the policy its ``policy``, the records its ``timeline``.
 */
export interface CaseFacts {
  schema: string;
  as_of: LocalDateTime;
  elsewhere: Record<'customer' | 'policy' | 'records', string>;
  case: {
    group_id: string; master: string; members: string[]; duplicates: string[];
    duplicate_reason: string | null; split_note: string | null; policy_id: string | null;
    event_type: string; event_date: LocalDate; storm: boolean; location: string | null; district: string | null;
    statuses: Record<string, string>; channels: Channel[]; opened_at: LocalDateTime; last_activity_at: LocalDateTime;
    /** The ticked intake form per claim (claims reported by call or free text have none). */
    intake_forms: Record<string, { areas: string | null; glass_broken: string | null; drivable: string | null }>;
  };
  lena: {
    dekra_commissioned: Statement | null;
    paid_and_closed: Statement | null;
    payout_promises: (Statement & { eur: number; working_days_text: string; working_days: number | null })[];
    last_message_says_dekra: boolean;
  };
  workshop: {
    approval_requests: (Statement & {
      claim_id: string; workshop: string | null; workshop_address: string | null; by_time: string; by_weekday: string;
      estimate_eur: number | null; estimate_quote: string | null;
      slot: { day: string; time: string } | null; fallback_slot: string | null;
    })[];
    assessor_figure: (Statement & { eur: number }) | null;
  };
  lawyer: {
    letters: (Statement & {
      claim_id: string; author: string | null; period_days: number; period_text: string; claimant: string;
      amount_stated: boolean; amount_eur: number | null; amount_quote: string | null;
    })[];
    other_driver_named: string | null;
  };
  rental: {
    rentals: { claim_id: string; provider: string; start: LocalDate; quote: string }[];
    ready_date: { date: LocalDate; message_id: string; quote: string } | null;
  };
  /** Every amount the data states; R1 and R6 compare the largest with the threshold. */
  amounts: { eur: number; kind: string; source: string; quote: string; text: string; sent_at: LocalDateTime }[];
  /** What only the AI reading found; null in the rules-only comparison run. */
  reading: {
    deadlines: { due: LocalDateTime; quote: string; text_kind: 'message' | 'call'; ref: string; who: string;
                 sent_at: LocalDateTime; claim_id: string }[];
    amounts: { eur: number; quote: string; text: string; sent_at: LocalDateTime }[];
    unread: string[];
  } | null;
  /** Car brands and plates the customer named in their own texts (check 10). */
  mentions: { ref: string; brands: string[]; plates: string[] }[];
}

export interface Claim {
  claim_id: string;
  opened_at: LocalDateTime;
  channel: Channel;
  event_type: string;
  event_date: LocalDate;
  policy_id: string | null;
  reported_name: string | null;
  reported_plate: string | null;
  reported_phone: string | null;
  reported_email: string | null;
  location: string | null;
  intake_summary: string | null;
  status: string;
  last_activity_at: LocalDateTime | null;
  notes: string | null;
  pending_draft_id: string | null;
  assigned_to: string | null;
  work_item_id: string;
  duplicate_of: string | null;
  policy_match: PolicyMatch;
  next_due: ClaimNextDue | null;   // P11
}

export interface QuestionCluster {
  intent: string;
  label: string;
  count: number;
  hint: string;
  work_items: { work_item_id: string; evidence: string }[];
  /** P5: Claude's answer-once text (a handbook gap is marked); "Please call me" also has a call guide. */
  answer: { text: string; origin: MessageOrigin; handbook_gap: boolean; basis: string[]; guide: string | null;
            flags: string[] } | null;
  open_slots: number;                 // keyed slots in the current texts that answer once fills
  work_items_with_slot: string[];
}

export interface Summary {
  consistency: ConsistencySummaryRow[];   // P14
  claude_answers: { file: string | null; written_with: string | null; prompt_version: string | null; used: number;
                    dropped: { key: string; reason: string }[]; by_kind: Record<string, number> };   // P5
  joins: Record<string, unknown>;          // P12: counts per kind and status; open, needs_confirmation
  queue: {
    claims: number; storm_claims: number; pre_storm_claims: number; work_items: number;
    storm_damage_events: number; duplicate_groups: number; duplicate_claims_merged: number;
    policies_linked_by_tool: number; policy_link_confidence: Record<string, number>;
    policies_unresolved: number; plate_corrections: number;
    orphan_messages: number; orphan_messages_linked: number;
  };
  lanes: Record<Lane, { label: string; work_items: number; claims: number; storm_work_items: number }>;
  storm_coverage: Record<Cover, number>;
  pending_drafts: {
    total: number; verdicts: Partial<Record<Verdict, number>>;
    flag_counts: Record<string, number>; storm_drafts_confirming_cover: number;
  };
  suggested_customer_replies: {
    total: number; auto_send_eligible: number; need_lena: number;
    with_block_flags: number; resends_of_lena_text: number;
    gated_until_link_confirmed: number;   // P10: replies waiting for Lena to confirm a policy link (D-11)
  };
  question_clusters: QuestionCluster[];
  /** SPEC 12.1: what every reply in the batch has; kind 'all' holds for every batch item, 'info' is a count. */
  batch: {
    count: number;
    by_channel: Partial<Record<ReplyChannel, number>>;
    criteria: { id: string; kind: 'all' | 'info'; label: string; holds: number }[];
    /** The autonomy policy would let the AI send the batch alone (rules.json "autonomy"). */
    auto_send_allowed: boolean;
  };
  handbook_checks: Record<RuleId, { title: string; applies: number; violation: number; action: number; ok: number; not_applicable: number }>;
  reading?: {   // P17
    version: string;
    readers: { file: string; kind?: string; model?: string | null; prompt_version?: string; read_at?: string; readings: number }[];
    texts: number; valid: number;
    issues: { file: string; source: string | null; id: string | null; problem: string }[];
    texts_unread: string[];
    comparison: Record<string, { both: number; rules_only: number; ai_only: number }>;
    agreement: { texts_compared: number; findings: number; both: number; rules_only: number; ai_only: number };
    question_types_only_ai_can_set: string[];
    lane_changes: { work_item: string; rules_only: Lane; combined: Lane; added_by_ai: string[] }[];
    work_items_with_ai_findings: number;
  };
  lena_baseline: {
    handled_drafts: number;
    status_counts: Record<string, number>;
    unchanged_rate: number;
    checker_vs_lena: {
      flagged_and_changed: number; flagged_but_sent_unchanged: number;
      not_flagged_but_changed: number; not_flagged_and_unchanged: number;
    };
    recall_on_lena_changes: number;
    clean_rate_on_unchanged: number;
    flags_removed_by_lena_edits: Record<string, number>;
    flags_on_discarded_drafts: Record<string, number>;
    categories_sent_unchanged: Record<string, number>;
  };
}

export interface Meta {
  generator: string;
  generated_at: LocalDateTime;
  source: string;
  rules_version: string;
  snapshot_at: LocalDateTime;
  workday_start: string;
  handler: string;
  timezone: string;
  storm: { name: string; event_type: string; event_date: LocalDate };
  language_note: string;
  schema_version?: number;  // P1
  data_version?: string;    // P1: hash of input + rules + Claude answers (+ workspace); keys the saved state
  snapshot_from?: string;   // P19: where the snapshot came from (argument, file name, default)
  workspace?: WorkspaceSummary | null;  // P18: Lena's work read back with --workspace, else null
  /** The imports into kumulus.db in this run: file, SHA-256, rows per sheet, issues. */
  imports?: ImportEntry[];
  /** config.yaml (I12): which keys are the handbook's numbers and which are decisions, with a note on each. */
  config?: { handbook: string[]; decisions: string[]; notes: Record<string, string> };
}

/** One import of an export file into kumulus.db (import_log). */
export interface ImportEntry {
  id: number;
  file: string;
  sha256: string;
  mode: string;
  imported_at: string;
  rows: Record<string, { inserted: number; identical: number; conflicts: number }>;
  issues: { kind: string; tab: string; row: number | null; detail: string }[];
}

/** P18: what the pipeline read back from a workspace.db downloaded from the app. */
export interface WorkspaceSummary {
  file: string;
  data_version: string | null;   // the data the work was done on
  actions: number;               // actions in the log that still stand (undone ones left out)
  replies_counted: number;       // replies to customers and logged calls counted as outbound (R7)
  links_rejected: number;        // links Lena rejected: the claim asks the customer for the policy
  claims_split: number;          // claims split from a merged case: each is now a case of its own
  deadlines_met: number;         // deadlines met by a handover or a message
  on_hold: number;               // cases on hold at the snapshot
  closed: number;                // cases closed by Lena with no message since
  later: string[];               // made after the snapshot: not counted yet
  not_found: string[];           // rows whose claims are not in this data (I18)
  not_applied: string[];         // a deadline named that this kind of action can't meet
}

/** P18: which action, to whom, meets which deadline (rules.json "workspace"); the app offers only these. */
export interface WorkspaceRules {
  note: string;
  deadline_met_by: Record<string, { handover?: string; message?: string }>;   // party or "any"
  teams: Record<string, string>;     // app_internal.to_team -> label
  parties: Record<string, string>;   // app_messages.to_party -> label
}

/**
 * Numbers and switches from config.yaml (I12), merged into the rules by the pipeline. The app reads every
 * threshold from here and never writes one into its code.
 */
export interface Thresholds {
  reply_sla_working_days: number;
  personenschaden_handover_hours: number;
  approval_tolerance_pct: number;
  assessor_threshold_eur: number;
  rental_max_days: number;
  rental_day_one_is_start_date: boolean;
  lawyer_deadline_days_default: number;
  payout_promise_working_days_default: number;
  due_now_window_minutes: number;          // D-14: a deadline closer than this pulls its item into step 1
  stale_days_waiting_on_third_party: number;
  unread_app_message_days: number;
  remind_customer_after_days: number;
  stale_days_invoice_unpaid: number;
  /** I32: a payout Lena promised that is late keeps the customer waiting too long (step 3), not a follow-up. */
  late_payout_waits_too_long: boolean;
  do_not_drive_first: boolean;
  partial_glass_out_of_batch: boolean;
  mirror_glass_counts_as_broken_glass: boolean;
  photos_complete_min: number;
  batch_min_link_confidence: string;
  one_number_target_pct: number;           // SPEC 13: the target for the one number in production
  on_site_assessment_min_cars: number;     // F11, I26: storm cars at one address that make an on-site visit worth proposing
}

export interface KumulusData {
  meta: Meta;
  rules: {
    handbook: { source: string; covers: Record<string, string>; rules: Record<string, string> };
    thresholds: Thresholds;
    autonomy: { note: string; auto_send_lanes: Lane[]; allowed_categories: MessageCategory[]; never_auto: string[] };
    lanes: {
      order: Lane[]; labels: Record<Lane, string>;
      review_sub_lanes: { order: SubLane[]; precedence: SubLane[]; labels: Record<SubLane, string> };  // P3
    };
    coverage: Record<string, unknown>;
    checks: CheckPatterns;             // P6: patterns for the live checks
    intents: IntentSpec[];             // P6
    intent_handling: { auto_answerable: string[] };
    matching: Record<string, unknown>; // weights and confidence thresholds of the policy links
    reading: Record<string, unknown>;  // P17: parameters and allowed values of the AI reading
    glossary: { note: string; terms: { term: string; meaning: string; source: string }[] };  // P7
    /** I12: which config keys come from the handbook and which are decisions, with the comment of each key. */
    config: { handbook: string[]; decisions: string[]; notes: Record<string, string> };
    workspace: WorkspaceRules;         // P18
  };
  summary: Summary;
  deadlines: QueueDeadline[];
  work_items: WorkItem[];
  claims: Record<string, Claim>;
  joins: Joins;                          // P12, P13
  policies: Record<string, Policy>;
  orphan_messages: {
    message_id: string; claim_id: string | null; method: string; sent_at: LocalDateTime;
    sender: string; recipient: string; via_noreply: boolean; notes: string[];
  }[];
  lena_history: Summary['lena_baseline'] & {
    rows: {
      draft_id: string; claim_id: string; event_type: string; lena_action: string;
      lena_changed: boolean; flagged: boolean; verdict: Verdict; category: MessageCategory;
      flags: string[]; flags_removed_by_lena: string[];
    }[];
  };
}

/** rules.json "checks" section (shipped in the JSON by P6). */
export interface CheckPatterns {
  cover_statement: string[];
  negative_cover: string[];
  /** Belongings in the car (laptop, sunglasses ...): a sentence that covers them is wrong whatever the policy. */
  belongings: string[];
  no_cost_promise: string[];
  amount: string[];
  unsupported_promises: { id: string; pattern: string; label: string }[];
  mobility_statement: string[];
  tone: string[];
  weekend_words: string[];
  drive_warning: string[];
  klarsicht: string[];
  injury_handover: string[];
  fault_talk: string[];
  asks_photos: string[];
  asks_location: string[];
  asks_police_ref: string[];
  asks_game_certificate: string[];
  asks_sketch: string[];
  /** Sentences that thank for or confirm something received; a document named there isn't asked for again. */
  acknowledges_receipt: string[];
  /** MOB: a sentence that refuses a rental car, and one that names the condition (only while it can't be driven). */
  rental_refused: string[];
  rental_condition: string[];
  defers_action: string[];
  third_party_greeting: string[];
  /** The category of a text, first that fits after coverage_or_amount (matched case-insensitively). */
  categories: { category: MessageCategory; pattern: string }[];
  categories_note: string;
}

export interface IntentSpec {
  id: string;
  label: string;
  patterns: string[];        // empty for status, next_steps, other: only the AI reading sets them (P17)
  draft_answers: string[];
}
