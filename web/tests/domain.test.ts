/**
 * The numbers SPEC.md quotes with a ✓, checked against the real pipeline output (formerly docs/spec-drafts/verify.ts).
 * If the data or the rules change, these tests say which sentence of the spec is no longer true.
 */
import { describe, expect, it } from 'vitest';
import { stepOf } from '../src/domain/steps';
import { loadData } from './support/data';

const data = loadData();
const items = data.work_items;
const countBy = <T,>(xs: T[], f: (x: T) => string) =>
  xs.reduce<Record<string, number>>((acc, x) => ((acc[f(x)] = (acc[f(x)] ?? 0) + 1), acc), {});

describe('the queue (SPEC 1, 9.1)', () => {
  it('cleans up the queue before 08:00', () => {
    const q = data.summary.queue;
    expect([q.duplicate_claims_merged, q.storm_damage_events, q.policy_link_confidence, q.plate_corrections, q.orphan_messages_linked])
      .toEqual([21, 189, { high: 58, medium: 11 }, 6, 11]);
  });

  it('turns 270 claims into 249 work items, 189 from the storm', () => {
    expect([Object.keys(data.claims).length, items.length, items.filter((it) => it.storm).length]).toEqual([270, 249, 189]);
  });

  it('links the orphan replies sent between 20 June and 10 July', () => {
    const sent = data.orphan_messages.map((o) => o.sent_at).sort();
    expect([sent[0]?.slice(0, 10), sent.at(-1)?.slice(0, 10)]).toEqual(['2026-06-20', '2026-07-10']);
  });
});

describe('deadlines (SPEC 10.5)', () => {
  it('has 28 top-level deadlines, the 4 lawyer letters on 17-24 July', () => {
    expect(data.deadlines.length).toBe(28);
    expect(data.deadlines.filter((x) => x.kind === 'lawyer_response').map((x) => x.due_at.slice(0, 10)).sort())
      .toEqual(['2026-07-17', '2026-07-23', '2026-07-23', '2026-07-24']);
  });

  it('puts the storm R7 deadlines between Tue 18:34 and Wed 07:36', () => {
    const due = items.filter((it) => it.storm).map((it) => it.deadlines.find((x) => x.kind === 'reply_sla')!.due_at).sort();
    expect([due[0], due.at(-1), due.filter((x) => x <= '2026-07-14T23:59').length, due.filter((x) => x > '2026-07-14T23:59').length])
      .toEqual(['2026-07-14T18:34', '2026-07-15T07:36', 129, 60]);
  });

  it('counts items by their earliest deadline: before Tue / Tue / Wed / none', () => {
    const earliest = (it: (typeof items)[number]) => it.deadlines.map((x) => x.due_at).sort()[0];
    expect([
      items.filter((it) => (earliest(it) ?? 'z') < '2026-07-14').length,
      items.filter((it) => earliest(it)?.startsWith('2026-07-14')).length,
      items.filter((it) => earliest(it)?.startsWith('2026-07-15')).length,
      items.filter((it) => !earliest(it)).length,
    ]).toEqual([20, 132, 60, 37]);
  });

  it('spreads the next deadlines over the day: before 18:00, evening, night, early Wednesday', () => {
    const due = items.map((w) => w.next_due?.due_at).filter((x): x is string => !!x && x >= '2026-07-14T07:45' && x <= '2026-07-15T07:45');
    expect([
      due.filter((x) => x < '2026-07-14T18:00').length,
      due.filter((x) => x >= '2026-07-14T18:00' && x < '2026-07-15T00:00').length,
      due.filter((x) => x >= '2026-07-15T00:00' && x < '2026-07-15T05:00').length,
      due.filter((x) => x >= '2026-07-15T05:00').length,
    ]).toEqual([2, 129, 16, 44]);
  });
});

describe('the Overview (SPEC 9)', () => {
  it('shows the storm coverage (I4)', () => {
    expect(data.summary.storm_coverage).toEqual({ Teilkasko: 84, Vollkasko: 77, Haftpflicht: 28 });
  });

  it("counts what Lena mustn't miss", () => {
    const s = (w: (typeof items)[number]) => w.signals;
    expect([
      items.filter((w) => s(w).must_not_drive).length,
      items.filter((w) => w.storm && s(w).must_not_drive).length,
      items.filter((w) => s(w).injury).length,
      items.filter((w) => s(w).vulnerable).length,
      items.filter((w) => s(w).needs_car.length > 0).length,
      items.filter((w) => s(w).callback_requested).length,
      items.filter((w) => s(w).frustration > 0).length,
      data.deadlines.filter((d) => d.kind === 'lawyer_response').length,
    ]).toEqual([46, 41, 1, 1, 38, 26, 45, 4]);
  });

  it('keeps every must-not-drive car in step 2 (storm and older) and lists the Haftpflicht cars', () => {
    expect([
      items.filter((it) => it.signals.must_not_drive && it.lane === 'safety').length,
      items.filter((it) => it.signals.must_not_drive && it.lane !== 'safety' && it.lane !== 'today').length,
      items.filter((it) => it.storm && it.signals.must_not_drive && it.lane === 'safety').length,
      items.filter((it) => it.storm && !it.coverage_check.covers_event).length,
      items.filter((it) => it.storm && it.location.startsWith('P+R Messestadt Ost')).length,
    ]).toEqual([46, 0, 41, 28, 31]);
  });

  it('answers the frequent questions once: 101 open questions of 13 types', () => {
    expect([items.reduce((n, it) => n + it.open_questions.length, 0), data.summary.question_clusters.length]).toEqual([101, 13]);
  });

  it('shows the batch by reply channel and its first due time', () => {
    const batch = items.filter((it) => stepOf(it) === 'batch');
    expect(countBy(batch, (it) => it.reply_channel)).toEqual({ app: 31, email: 16, whatsapp: 4, sms: 7 });
    const firstDue = (step: string) =>
      items.filter((it) => stepOf(it) === step && it.next_due).map((it) => it.next_due!.due_at).sort()[0]?.slice(11);
    // Safety includes older overdue glass claims, so its earliest due is before the storm wave.
    expect([firstDue('safety'), firstDue('batch')]).toEqual(['09:39', '18:35']);
  });
});

describe('checks and evidence (SPEC 16)', () => {
  it('records 11 handbook entries for every item (P15)', () => {
    expect(items.every((it) => it.rule_checks.length === 11)).toBe(true);
    expect(countBy(items, (it) => it.rule_checks.find((e) => e.rule === 'R6')!.status)).toEqual({ action: 212, ok: 35, not_applicable: 2 });
  });

  it('blocks every pending AI draft (F3)', () => {
    const pd = data.summary.pending_drafts;
    expect([pd.total, pd.verdicts.block, pd.storm_drafts_confirming_cover]).toEqual([213, 213, 210]);
    expect([pd.flag_counts.DEDUCTIBLE_IGNORED, pd.flag_counts.ASKS_FOR_PHOTOS_AGAIN, pd.flag_counts.GLASS_48H]).toEqual([72, 124, 40]);
  });

  it("compares the checker with Lena's own handling (F10)", () => {
    const lb = data.summary.lena_baseline;
    expect([
      lb.handled_drafts, lb.checker_vs_lena.flagged_and_changed, lb.checker_vs_lena.not_flagged_but_changed,
      lb.checker_vs_lena.not_flagged_and_unchanged, lb.status_counts.sent_unchanged,
    ]).toEqual([91, 56, 0, 34, 35]);
  });

  it('reads every inbound text (P17)', () => {
    const rd = data.summary.reading!;
    expect([rd.texts, rd.valid, rd.texts_unread.length, rd.lane_changes.length]).toEqual([445, 445, 0, 0]);
    expect([rd.agreement.both, rd.agreement.rules_only, rd.agreement.ai_only]).toEqual([432, 28, 22]);
    const inbound = items.flatMap((w) => w.timeline).filter((e) => e.kind === 'message' && e.direction === 'inbound' && e.body);
    expect(inbound.filter((e) => (e as { reading?: { status: string } }).reading?.status !== 'read').length).toBe(0);
  });
});
