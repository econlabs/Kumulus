/**
 * Filters and search of the Claims list (SPEC 10.4). They live in the URL (`#/claims?step=batch&tag=injury`), so
 * every Overview tile opens exactly its work items (I7) and a filtered list can be linked.
 *
 * A filter only narrows the list; the steps, statuses and deadlines it tests come from the pipeline and the clock.
 */
import type { WorkItem } from './types';
import type { RowStatus } from './caseState';
import type { StepId } from './steps';
import { toMin, type Minutes } from './time';
import { districtOf } from './grouping';

/** Tags the Overview links to (9.4 "Don't miss"), tested on the pipeline's signals. */
export const TAG_FILTERS: Record<string, { label: string; test: (it: WorkItem) => boolean }> = {
  must_not_drive: { label: 'Must not drive', test: (it) => it.signals.must_not_drive },
  injury: { label: 'Possible injury', test: (it) => it.signals.injury },
  vulnerable: { label: 'Vulnerable customer', test: (it) => Boolean(it.signals.vulnerable) },
  needs_car: { label: 'Needs the car', test: (it) => it.signals.needs_car.length > 0 },
  callback: { label: 'Wants a call', test: (it) => it.signals.callback_requested },
  frustrated: { label: 'Frustrated', test: (it) => it.signals.frustration > 0 },
  confirm_link: { label: 'Link to confirm', test: (it) => it.unconfirmed_links.length > 0 },
  lawyer: { label: 'Lawyer letter', test: (it) => it.deadlines.some((d) => d.kind === 'lawyer_response') },
};

export interface ClaimFilters {
  step: StepId | null;
  /** Ids of TAG_FILTERS, or tags of the pipeline as written on the item ("Reported 2x"). */
  tags: string[];
  status: RowStatus[];
  channel: string[];
  coverage: string[];
  /** Districts of the claim location (aliases merged by the pipeline, P13): a filter since I26, no longer a tab. */
  district: string[];
  /** One address exactly ("P+R Messestadt Ost, Riem"), from the Overview's on-site proposal (F11). */
  place: string | null;
  /**
   * Items whose earliest open deadline has passed (`due=overdue`, the deadline bar's count and the Overview tile,
   * I30), falls due within 24 hours (`due=next_24h`) or falls in [from, to) (a column of the day timeline).
   */
  due: DueFilter | null;
  /** Items with a pending AI draft that raises this flag (chart d on How it works). */
  flag: string | null;
  search: string;
}

/** The deadline filters: named windows that move with the clock, or a fixed range. */
export type DueFilter = 'overdue' | 'next_24h' | { from: Minutes; to: Minutes };

/** Minutes in "within 24 hours" (the Overview's tile counts the same window). */
const DAY: Minutes = 1440;

export const NO_FILTERS: ClaimFilters = { step: null, tags: [], status: [], channel: [], coverage: [], district: [], place: null, due: null, flag: null, search: '' };

/** The filters a URL carries. */
export function parseFilters(params: URLSearchParams): ClaimFilters {
  const list = (key: string) => params.getAll(key).flatMap((v) => v.split(',')).filter(Boolean);
  const dueParam = params.get('due');
  const due = dueParam?.split('..');
  return {
    step: (params.get('step') as StepId | null) ?? null,
    tags: list('tag'),
    status: list('status') as RowStatus[],
    channel: list('channel'),
    coverage: list('coverage'),
    district: list('district'),
    place: params.get('place'),
    due:
      dueParam === 'overdue' || dueParam === 'next_24h'
        ? dueParam
        : due?.length === 2 && due[0] && due[1]
          ? { from: toMin(due[0]), to: toMin(due[1]) }
          : null,
    flag: params.get('flag'),
    search: params.get('q') ?? '',
  };
}

/** True if any filter or search is set. */
export const hasFilters = (f: ClaimFilters): boolean =>
  Boolean(f.step || f.tags.length || f.status.length || f.channel.length || f.coverage.length || f.district.length || f.place || f.due || f.flag || f.search.trim());

/** The words a search looks in: name, plate, claim ids, policy id, e-mail and phone (10.4). */
function searchable(it: WorkItem): string {
  return [
    it.customer.name, ...it.customer.reported_names, it.customer.email, it.customer.phone, it.policy?.plate,
    it.policy?.policy_id, ...it.claim_ids,
  ]
    .filter(Boolean)
    .join(' ')
    .toLowerCase();
}

/** Plates and phone numbers are found with or without spaces and dashes. */
const compact = (s: string) => s.replace(/[\s-]/g, '');

/** What the filters need to know about an item beyond the data: its step and status now, its next open due time. */
export interface FilterFacts {
  step: StepId;
  status: RowStatus;
  nextDue: Minutes | null;
}

/** Whether a due time falls in the deadline filter at the clock's time `now`. */
function inDue(due: Minutes | null, f: DueFilter, now: Minutes): boolean {
  if (due === null) return false;
  if (f === 'overdue') return due < now;
  if (f === 'next_24h') return due >= now && due <= now + DAY;
  return due >= f.from && due < f.to;
}

/** True if the item passes every filter; `now` is the clock's time (for the overdue and 24-hour filters). */
export function passes(it: WorkItem, facts: FilterFacts, f: ClaimFilters, now: Minutes = 0): boolean {
  if (f.step && facts.step !== f.step) return false;
  if (f.status.length && !f.status.includes(facts.status)) return false;
  if (f.channel.length && !f.channel.includes(it.reply_channel)) return false;
  if (f.coverage.length && !f.coverage.includes(it.coverage_check.coverage)) return false;
  if (f.district.length && !f.district.includes(districtOf(it))) return false;
  if (f.place && it.location !== f.place) return false;
  for (const tag of f.tags) {
    const known = TAG_FILTERS[tag];
    if (known ? !known.test(it) : !it.tags.includes(tag)) return false;
  }
  if (f.due && !inDue(facts.nextDue, f.due, now)) return false;
  if (f.flag && !it.ai_drafts.some((d) => d.flags.some((x) => x.id === f.flag))) return false;
  const q = f.search.trim().toLowerCase();
  if (q) {
    const text = searchable(it);
    if (!text.includes(q) && !compact(text).includes(compact(q))) return false;
  }
  return true;
}
