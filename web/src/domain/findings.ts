/**
 * The findings of the export (SPEC section 1, F1–F11) as numbers computed from the pipeline's output, for How it
 * works. Nothing here is typed in by hand: every count is read from the summary or counted over the work items, so
 * the page stays true when the data changes.
 */
import type { KumulusData, WorkItem } from './types';
import { endOfDay, startOfDay, toMin, type Minutes } from './time';

export interface Findings {
  /** F1 */
  claims: number;
  workItems: number;
  duplicatesMerged: number;
  storm: number;
  older: number;
  /** F2 */
  linkedByTool: number;
  linkConfidence: Record<string, number>;
  platesCorrected: number;
  /** F3 */
  pendingDrafts: number;
  draftsBlocked: number;
  stormDraftsConfirmingCover: number;
  flag: (id: string) => number;
  /** F4 */
  stormNotCovered: number;
  stormNotCoveredDraftsSayCovered: number;
  /** F5: the hard deadlines of the snapshot's day. */
  hardToday: { title: string; due: Minutes; itemId: string }[];
  /** F6 */
  orphanReplies: number;
  orphanFrom: Minutes | null;
  orphanTo: Minutes | null;
  /** F7 */
  mustNotDriveStorm: number;
  safetySimple: number;
  safetyWithMore: number;
  /** F8 */
  openQuestions: number;
  questionTypes: number;
  topQuestions: { label: string; count: number }[];
  /** F9: storm first replies (R7). */
  firstReplies: number;
  firstDue: Minutes | null;
  dueBySnapshotMidnight: number;
  overnight: number;
  lastDue: Minutes | null;
  /** F10 */
  lena: KumulusData['summary']['lena_baseline'];
  /** F11: the place where most storm cars stood. */
  biggestPlace: { place: string; count: number } | null;
}

/** The earliest R7 deadline of an item, or null. */
const replyDue = (it: WorkItem): Minutes | null => {
  const d = it.deadlines.find((x) => x.kind === 'reply_sla');
  return d ? toMin(d.due_at) : null;
};

export function findings(data: KumulusData): Findings {
  const s = data.summary;
  const W = data.work_items;
  const storm = W.filter((it) => it.storm);
  const snapshot = toMin(data.meta.snapshot_at);
  const midnight = endOfDay(snapshot);

  const dues = storm.map(replyDue).filter((d): d is Minutes => d !== null).sort((a, b) => a - b);
  const notCovered = storm.filter((it) => it.coverage_check.covers_event === false);
  const safety = W.filter((it) => it.lane === 'safety');
  const places = new Map<string, number>();
  for (const it of storm) if (it.location) places.set(it.location, (places.get(it.location) ?? 0) + 1);
  const [place] = [...places].sort((a, b) => b[1] - a[1]);
  const orphanTimes = data.orphan_messages.map((o) => toMin(o.sent_at)).sort((a, b) => a - b);

  return {
    claims: s.queue.claims,
    workItems: s.queue.work_items,
    duplicatesMerged: s.queue.duplicate_claims_merged,
    storm: storm.length,
    older: W.length - storm.length,
    linkedByTool: s.queue.policies_linked_by_tool,
    linkConfidence: s.queue.policy_link_confidence,
    platesCorrected: s.queue.plate_corrections,
    pendingDrafts: s.pending_drafts.total,
    draftsBlocked: s.pending_drafts.verdicts.block ?? 0,
    stormDraftsConfirmingCover: s.pending_drafts.storm_drafts_confirming_cover,
    flag: (id) => s.pending_drafts.flag_counts[id] ?? 0,
    stormNotCovered: notCovered.length,
    stormNotCoveredDraftsSayCovered: notCovered.filter((it) => it.ai_drafts.some((d) => d.flags.some((f) => f.id.startsWith('COVER')))).length,
    hardToday: data.deadlines
      .filter((d) => d.hard && toMin(d.due_at) >= startOfDay(snapshot) && toMin(d.due_at) < midnight)
      .map((d) => ({ title: d.title, due: toMin(d.due_at), itemId: d.work_item_id })),
    orphanReplies: s.queue.orphan_messages,
    orphanFrom: orphanTimes[0] ?? null,
    orphanTo: orphanTimes.at(-1) ?? null,
    mustNotDriveStorm: storm.filter((it) => it.signals.must_not_drive).length,
    // The pipeline marks every other open point of a do-not-drive item with "Also open: …" (I13).
    safetyWithMore: safety.filter((it) => it.reasons.some((r) => r.startsWith('Also open'))).length,
    safetySimple: safety.filter((it) => !it.reasons.some((r) => r.startsWith('Also open'))).length,
    openQuestions: s.question_clusters.reduce((n, c) => n + c.count, 0),
    questionTypes: s.question_clusters.length,
    topQuestions: s.question_clusters.slice(0, 4).map((c) => ({ label: c.label, count: c.count })),
    firstReplies: dues.length,
    firstDue: dues[0] ?? null,
    dueBySnapshotMidnight: dues.filter((d) => d < midnight).length,
    overnight: dues.filter((d) => d >= midnight).length,
    lastDue: dues.at(-1) ?? null,
    lena: s.lena_baseline,
    biggestPlace: place ? { place: place[0], count: place[1] } : null,
  };
}
