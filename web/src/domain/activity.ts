/**
 * The record of the day (SPEC 14.6, decision I5): what each action was, which actions can still be undone, the
 * filters of the Activity pane, and the CSV of the log.
 *
 * The record is append-only (14.1). An undo is a row of its own and marks the action it undid; nothing is ever
 * deleted, so the log always shows the whole morning.
 */
import type { KumulusData, WorkItem } from './types';
import type { ActivityEntry } from './workspace';
import { fromMin } from './time';

/** What kind of work an action was, for the filters and the labels. */
export type ActivityKind = 'reply' | 'call' | 'lawyer' | 'handover' | 'answer' | 'link' | 'state' | 'split' | 'draft' | 'undo';

/** The kind of an action. */
export function kindOf(e: ActivityEntry): ActivityKind {
  switch (e.type) {
    case 'send_reply':
      return e.message?.toParty === 'customer' ? 'reply' : 'lawyer';
    case 'log_call':
      return 'call';
    case 'send_internal':
      return 'handover';
    case 'approve_answer':
      return 'answer';
    case 'confirm_link':
    case 'reject_link':
      return 'link';
    case 'hold':
    case 'close':
    case 'reopen':
    case 'checked':
      return 'state';
    case 'split':
      return 'split';
    case 'discard_ai_draft':
      return 'draft';
    default:
      return 'undo';
  }
}

/** Who an action reached: the customer (a reply or a call), someone outside (a lawyer), or nobody outside. */
export type Audience = 'customer' | 'outside' | 'internal';

export function audienceOf(e: ActivityEntry): Audience {
  const kind = kindOf(e);
  return kind === 'reply' || kind === 'call' ? 'customer' : kind === 'lawyer' ? 'outside' : 'internal';
}

/**
 * True while an action can be undone (14.6): it stands, it isn't an undo itself, and nothing later on the same case
 * depends on it (a later action that still stands). An approved answer can be undone while no later approval of the
 * same question type stands.
 */
export function canUndo(e: ActivityEntry, all: readonly ActivityEntry[]): boolean {
  if (e.undone || e.type === 'undo') return false;
  const caseOf = (x: ActivityEntry) => x.caseId ?? x.itemId;
  const sameSubject = (x: ActivityEntry) =>
    e.type === 'approve_answer' ? x.type === 'approve_answer' && x.payload.intent === e.payload.intent : caseOf(x) !== null && caseOf(x) === caseOf(e);
  return !all.some((x) => x.id > e.id && !x.undone && x.type !== 'undo' && sameSubject(x));
}

/** The filters of the log (14.6), as the URL carries them (`#/activity?kind=handover&batch=B-…`). */
export interface ActivityFilters {
  kind: ActivityKind | null;
  audience: Audience | null;
  batch: string | null;
  step: string | null;
}

export function parseActivityFilters(params: URLSearchParams): ActivityFilters {
  return {
    kind: (params.get('kind') as ActivityKind | null) ?? null,
    audience: (params.get('to') as Audience | null) ?? null,
    batch: params.get('batch'),
    step: params.get('step'),
  };
}

/** True if the entry passes the filters; `stepOf` gives the work-plan step of the case it belongs to now. */
export function passesActivity(e: ActivityEntry, f: ActivityFilters, stepOf: (caseId: string) => string | null, caseId: string | null): boolean {
  if (f.kind && kindOf(e) !== f.kind) return false;
  if (f.audience && audienceOf(e) !== f.audience) return false;
  if (f.batch && e.batchId !== f.batch) return false;
  if (f.step && (caseId === null || stepOf(caseId) !== f.step)) return false;
  return true;
}

/**
 * The case an action belongs to in this data (I18): its own work item if it still exists, else the case that now
 * holds any of its claims (new data may have made another claim the kept one), else null: "not found".
 */
export type CaseResolver = (itemId: string | null, claimIds: readonly string[]) => string | null;

export function caseResolver(data: KumulusData, items: ReadonlyMap<string, WorkItem>): CaseResolver {
  return (itemId, claimIds) => {
    if (itemId && items.has(itemId)) return itemId;
    for (const cid of [itemId, ...claimIds]) {
      const holder = cid ? data.claims[cid]?.work_item_id : undefined;
      if (holder && items.has(holder)) return holder;
    }
    return null;
  };
}

/** A CSV field: quoted when it holds a comma, a quote or a line break (RFC 4180). */
function field(value: string | number | null | undefined): string {
  const s = value === null || value === undefined ? '' : String(value);
  return /[",\r\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s;
}

/** The log as CSV, oldest first: one row per action, with the text that went out. */
export function activityCsv(entries: readonly ActivityEntry[], resolve: CaseResolver, items: ReadonlyMap<string, WorkItem>, describeEntry: (e: ActivityEntry) => string): string {
  const header = ['action_id', 'simulated_time', 'real_time', 'type', 'what', 'work_item', 'customer', 'claim', 'batch', 'undone', 'undoes', 'to', 'channel', 'subject', 'text', 'data_version'];
  const rows = entries.map((e) => {
    const caseId = resolve(e.itemId, e.claimIds);
    const to = e.message ? (e.message.recipient ?? e.message.toParty) : e.handover ? e.handover.toTeam : '';
    return [
      e.id, fromMin(e.at), e.atReal, e.type, describeEntry(e), caseId ?? e.itemId ?? '', caseId ? (items.get(caseId)?.customer.name ?? '') : '',
      e.claimId ?? '', e.batchId ?? '', e.undone ? 'yes' : '', e.undoes ?? '', to, e.message?.channel ?? '',
      e.message?.subject ?? e.handover?.subject ?? '', e.message?.body ?? e.handover?.body ?? (typeof e.payload.text === 'string' ? e.payload.text : ''),
      e.dataVersion,
    ].map(field);
  });
  return [header.join(','), ...rows.map((r) => r.join(','))].join('\r\n') + '\r\n';
}
