// Verifies the code drafts in SPEC.md against the real pipeline output.
// Run from docs/spec-drafts after the pipeline has written prep/output: npm install && npm run verify
import { readFileSync } from 'node:fs';
import type { CheckPatterns, IntentSpec, KumulusData } from './src/types';
import { countdown, formatDue, formatTime, toMin } from './src/time';
import { GROUP_TABS, WORK_PLAN, comparator, deadlineAlerts, groupItems, hasUnconfirmedLink, stepOf } from './src/workplan';
import { heroMetric, type UserAction } from './src/metric';
import { applyAnswer, openSlotCount, parseSlots } from './src/placeholders';
import { checkText, contextFor } from './src/checks';

const [dataPath = '../../prep/output/kumulus_data.json'] = process.argv.slice(2);
const data = JSON.parse(readFileSync(dataPath, 'utf8')) as KumulusData;
// P6: the live checks use the patterns shipped in the JSON, the same the pipeline used.
const rules: { checks: CheckPatterns; intents: IntentSpec[] } = data.rules;
const items = data.work_items;
let failures = 0;
/** JSON with object keys sorted, so key order never makes two equal objects differ. */
const stable = (v: unknown): string => JSON.stringify(v, (_k, x) =>
  x && typeof x === 'object' && !Array.isArray(x) ? Object.fromEntries(Object.entries(x).sort(([a], [b]) => a.localeCompare(b))) : x);
const expect = (label: string, actual: unknown, wanted: unknown) => {
  const ok = stable(actual) === stable(wanted);
  if (!ok) failures++;
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${label}: ${JSON.stringify(actual)}${ok ? '' : `  (wanted ${JSON.stringify(wanted)})`}`);
};

// --- time ------------------------------------------------------------------------------------
const now = toMin(data.meta.snapshot_at);
expect('snapshot', `${formatTime(now)}`, '07:45');
expect('countdown 12:00', countdown(toMin('2026-07-14T12:00'), now), 'in 4 h 15 min');
expect('countdown overdue', countdown(toMin('2026-07-14T12:00'), toMin('2026-07-14T12:30')), 'overdue by 30 min');
expect('formatDue next day', formatDue(toMin('2026-07-15T07:36'), now), 'Wed 15 Jul, 07:36');

// --- work plan -------------------------------------------------------------------------------
const perStep = Object.fromEntries(WORK_PLAN.map((s) => [s.id, items.filter((it) => stepOf(it) === s.id).length]));
expect('items per work-plan step', perStep, {
  today: 3, safety: 41, overdue: 13, batch: 58, confirm_link: 3, questions: 49, not_covered: 20, call: 18, lawyer: 4, follow_up: 22, no_action: 18,
});

const sorted = [...items].sort(comparator('urgency', now));
console.log('\nUrgency order, first 8:');
for (const it of sorted.slice(0, 8))
  console.log(`  ${stepOf(it).padEnd(11)} ${it.id}  due ${it.next_due ? formatDue(toMin(it.next_due.due_at), now) : '-'}  attention ${it.attention}  ${it.customer.name}`);
expect('first three are the hard deadlines by time', sorted.slice(0, 3).map((it) => it.next_hard_due?.due_at.slice(11)), ['12:00', '17:12', '23:59']);
expect('step order is monotonic', sorted.every((it, i) => i === 0 || WORK_PLAN.findIndex((s) => s.id === stepOf(sorted[i - 1]!)) <= WORK_PLAN.findIndex((s) => s.id === stepOf(it))), true);

// --- grouping tabs ---------------------------------------------------------------------------
const labels = Object.fromEntries(data.summary.question_clusters.map((c) => [c.intent, c.label]));
console.log('');
for (const tab of GROUP_TABS) {
  const groups = groupItems(items, tab.id, 'urgency', now, { questionLabels: labels });
  console.log(`Tab ${tab.title}: ` + groups.map((g) => `${g.title} ${g.items.length}`).join(' | '));
}
const q = groupItems(items, 'question', 'urgency', now, { questionLabels: labels });
expect('question tab: biggest group', [q[0]?.title, q[0]?.items.length], ['Please call me', 26]);

// --- numbers quoted in SPEC.md ----------------------------------------------------------------
const countBy = <T,>(xs: T[], f: (x: T) => string) => xs.reduce<Record<string, number>>((acc, x) => ((acc[f(x)] = (acc[f(x)] ?? 0) + 1), acc), {});
const sizes = (by: Parameters<typeof groupItems>[1]) =>
  Object.fromEntries(groupItems(items, by, 'urgency', now, { questionLabels: labels }).map((g) => [g.id, g.items.length]));
const needYou = ['today', 'safety', 'overdue', 'confirm_link', 'questions', 'not_covered', 'call', 'lawyer'];
expect('split: need Lena / one approval / nothing today',
  [items.filter((it) => needYou.includes(stepOf(it))).length, items.filter((it) => stepOf(it) === 'batch').length,
   items.filter((it) => ['follow_up', 'no_action'].includes(stepOf(it))).length], [151, 58, 40]);
expect('due tab at 07:45', sizes('due'), { overdue: 21, later_today: 131, tomorrow: 60, none: 37 });
expect('channel tab', sizes('channel'), { app: 157, email: 53, whatsapp: 26, sms: 13 });
expect('coverage tab', sizes('coverage'), { Teilkasko: 108, Vollkasko: 112, Haftpflicht: 29 });
expect('location tab, top three', Object.entries(sizes('location')).slice(0, 3), [['Riem', 31], ['Isarvorstadt', 27], ['Sendling', 23]]);
expect('batch by reply channel', countBy(items.filter((it) => stepOf(it) === 'batch'), (it) => it.reply_channel), { app: 31, email: 16, whatsapp: 4, sms: 7 });
const firstDue = (step: string) => items.filter((it) => stepOf(it) === step && it.next_due).map((it) => it.next_due!.due_at).sort()[0]?.slice(11);
expect('first due in safety / batch', [firstDue('safety'), firstDue('batch')], ['18:34', '18:35']);
expect('top-level deadlines', data.deadlines.length, 28);
expect('lawyer deadlines', data.deadlines.filter((x) => x.kind === 'lawyer_response').map((x) => x.due_at.slice(0, 10)).sort(),
  ['2026-07-17', '2026-07-23', '2026-07-23', '2026-07-24']);
expect('open questions and types', [items.reduce((n, it) => n + it.open_questions.length, 0), data.summary.question_clusters.length], [101, 13]);
expect('queue clean-up', [data.summary.queue.duplicate_claims_merged, data.summary.queue.storm_damage_events,
  data.summary.queue.policy_link_confidence, data.summary.queue.plate_corrections, data.summary.queue.orphan_messages_linked],
  [21, 189, { high: 58, medium: 11 }, 6, 11]);
expect('storm cars that must not be driven: safety / review', [
  items.filter((it) => it.storm && it.signals.must_not_drive && it.lane === 'safety').length,
  items.filter((it) => it.storm && it.signals.must_not_drive && it.lane === 'review').length], [41, 0]);
expect('Haftpflicht storm cars', items.filter((it) => it.storm && !it.coverage_check.covers_event).length, 28);
expect('cars at P+R Messestadt Ost', items.filter((it) => it.storm && it.location.startsWith('P+R Messestadt Ost')).length, 31);
const stormDue = items.filter((it) => it.storm).map((it) => it.deadlines.find((x) => x.kind === 'reply_sla')!.due_at).sort();
expect('storm R7: first, last, by midnight, overnight', [stormDue[0], stormDue.at(-1), stormDue.filter((x) => x <= '2026-07-14T23:59').length,
  stormDue.filter((x) => x > '2026-07-14T23:59').length], ['2026-07-14T18:34', '2026-07-15T07:36', 129, 60]);
const earliest = (it: (typeof items)[number]) => it.deadlines.map((x) => x.due_at).sort()[0];
expect('items by earliest deadline: before Tue / Tue / Wed / none', [
  items.filter((it) => (earliest(it) ?? 'z') < '2026-07-14').length,
  items.filter((it) => earliest(it)?.startsWith('2026-07-14')).length,
  items.filter((it) => earliest(it)?.startsWith('2026-07-15')).length,
  items.filter((it) => !earliest(it)).length], [20, 132, 60, 37]);
expect('R7 deadlines by day: before Tue / Tue / Wed', [
  items.flatMap((it) => it.deadlines).filter((x) => x.kind === 'reply_sla' && x.due_at < '2026-07-14').length,
  items.flatMap((it) => it.deadlines).filter((x) => x.kind === 'reply_sla' && x.due_at.startsWith('2026-07-14')).length,
  items.flatMap((it) => it.deadlines).filter((x) => x.kind === 'reply_sla' && x.due_at.startsWith('2026-07-15')).length], [17, 131, 60]);
expect('P15: 11 handbook entries for every item', items.every((it) => it.rule_checks.length === 11), true);
expect('P15: R6 decisions', countBy(items, (it) => it.rule_checks.find((e) => e.rule === 'R6')!.status), { action: 212, ok: 35, not_applicable: 2 });
const pd = data.summary.pending_drafts;
expect('F3: pending AI drafts, all blocked, storm drafts confirming cover', [pd.total, pd.verdicts.block, pd.storm_drafts_confirming_cover], [213, 213, 210]);
expect('F3: deductible ignored, photos asked again, glass in 48 h',
  [pd.flag_counts.DEDUCTIBLE_IGNORED, pd.flag_counts.ASKS_FOR_PHOTOS_AGAIN, pd.flag_counts.GLASS_48H], [72, 124, 40]);
const lb = data.summary.lena_baseline;
expect('F10: handled, changed and flagged, unchanged and clean, unchanged total',
  [lb.handled_drafts, lb.checker_vs_lena.flagged_and_changed, lb.checker_vs_lena.not_flagged_but_changed,
   lb.checker_vs_lena.not_flagged_and_unchanged, lb.status_counts.sent_unchanged], [91, 56, 0, 34, 35]);
expect('orphan replies sent between', [data.orphan_messages.map((o) => o.sent_at).sort()[0]?.slice(0, 10), data.orphan_messages.map((o) => o.sent_at).sort().at(-1)?.slice(0, 10)],
  ['2026-06-20', '2026-07-10']);

// --- the one number --------------------------------------------------------------------------
const m0 = heroMetric(items, [], now);
expect('hero at 07:45', [m0.inTime, m0.total, m0.open, formatTime(m0.nextDue!), m0.dueToday], [0, 189, 189, '18:34', 129]);
const batch: UserAction[] = items.filter((it) => stepOf(it) === 'batch').map((it, i) => ({
  id: `a${i}`, at: toMin('2026-07-14T09:30'), type: 'send_reply', itemId: it.id, payload: { blockFlags: [], openSlots: 0 },
}));
const m1 = heroMetric(items, batch, toMin('2026-07-14T09:31'));
expect('hero after batch approval at 09:30', [m1.inTime, (m1.share * 100).toFixed(1)], [58, '30.7']);
const m2 = heroMetric(items, batch, toMin('2026-07-15T08:00'));
expect('hero next morning, only the batch done', [m2.inTime, m2.missed, m2.open], [58, 131, 0]);

// --- D-11 medium links, D-12 escalation, D-13 alerts ----------------------------------------------
expect('items with a medium-confidence link, by step', countBy(items.filter(hasUnconfirmedLink), (it) => stepOf(it)),
  { confirm_link: 3, questions: 4, safety: 3, not_covered: 1 });
const inStep1 = (t: string) => items.filter((it) => stepOf(it, toMin(t)) === 'today').length;
expect('step 1 size at 07:45 / 16:30 / 17:30 / 18:40', [inStep1('2026-07-14T07:45'), inStep1('2026-07-14T16:30'), inStep1('2026-07-14T17:30'), inStep1('2026-07-14T18:40')], [3, 3, 29, 60]);
expect('lawyer deadline escalates on its day', stepOf(items.find((it) => it.id === 'KS-26-107629')!, toMin('2026-07-17T08:00')), 'today');
const al = (t: string) => deadlineAlerts(items, toMin(t), () => false);
expect('alerts at 07:45 (all overdue)', [al('2026-07-14T07:45').length, al('2026-07-14T07:45').filter((a) => a.hard).length], [21, 0]);
expect('alerts at 10:30: repair approval due 12:00 is first', al('2026-07-14T10:30')[0]?.title.slice(0, 31), 'Send the repair approval (Repar');

// --- slots / answer once ---------------------------------------------------------------------
const customerMsgs = items.flatMap((it) => it.suggested_messages.filter((mm) => mm.to === 'customer'));
const slotCounts = customerMsgs.map((mm) => openSlotCount(mm.text));
expect('messages with [[LENA]] slots', slotCounts.filter((n) => n > 0).length, customerMsgs.filter((mm) => mm.placeholders.length > 0).length);
const sample = 'Hello,\n\n[[LENA#flat_amount: Customer asked about a flat amount.]]\n\n[[LENA#premium: Will my premium go up?]]\n\nKind regards';
const filled = applyAnswer(sample, 'flat_amount', 'We pay what Dekra assesses; there is no flat amount.');
expect('applyAnswer fills only its key', parseSlots(filled).map((s) => s.key), ['premium']);

// --- live checks: parity with Python ---------------------------------------------------------
let drafts = 0, draftMismatch = 0, msgs = 0, msgMismatch = 0;
const show: string[] = [];
for (const it of items) {
  for (const d of it.ai_drafts) {
    drafts++;
    const ts = checkText(d.text, contextFor(data, it, d.claim_id, now), rules.checks, rules.intents).map((f) => f.id).filter((id) => id !== 'OPEN_SLOT').sort();
    const py = d.flags.filter((f) => !f.gate).map((f) => f.id).sort();
    if (JSON.stringify(ts) !== JSON.stringify(py)) { draftMismatch++; if (show.length < 5) show.push(`draft ${d.draft_id}: ts=${ts} py=${py}`); }
  }
  for (const mm of it.suggested_messages) {
    if (!mm.check || mm.to !== 'customer') continue;
    msgs++;
    const ts = checkText(mm.text, contextFor(data, it, it.master_claim_id, now), rules.checks, rules.intents).map((f) => f.id).filter((id) => id !== 'OPEN_SLOT').sort();
    const py = mm.check.flags.filter((f) => !f.gate).map((f) => f.id).sort();   // gates are lifted in the app
    if (JSON.stringify(ts) !== JSON.stringify(py)) { msgMismatch++; if (show.length < 10) show.push(`msg ${it.id}: ts=${ts} py=${py}`); }
  }
}
show.forEach((s) => console.log('  ' + s));
expect(`check parity on ${drafts} AI drafts (mismatches)`, draftMismatch, 0);
expect(`check parity on ${msgs} suggested replies (mismatches)`, msgMismatch, 0);

// Overview pane (SPEC section 9, I4, I7)
expect('storm coverage (I4)', data.summary.storm_coverage, { Teilkasko: 84, Vollkasko: 77, Haftpflicht: 28 });
{
  const W = data.work_items;
  const sig = (w: (typeof W)[number]) => w.signals;
  expect("don't miss: must not drive (all, storm), injury, vulnerable, needs car, wants a call, frustrated, lawyer letters", [
    W.filter((w) => sig(w).must_not_drive).length, W.filter((w) => w.storm && sig(w).must_not_drive).length,
    W.filter((w) => sig(w).injury).length, W.filter((w) => sig(w).vulnerable).length,
    W.filter((w) => sig(w).needs_car.length > 0).length, W.filter((w) => sig(w).callback_requested).length,
    W.filter((w) => sig(w).frustration > 0).length, data.deadlines.filter((d) => d.kind === 'lawyer_response').length,
  ], [46, 41, 1, 1, 38, 26, 45, 4]);
  const due = W.map((w) => w.next_due?.due_at).filter((x): x is string => !!x && x >= '2026-07-14T07:45' && x <= '2026-07-15T07:45');
  expect('deadlines per hour: before 18:00, 18:00-23:59, Wed 00-04:59, Wed 05-07:45 (within 24 h)', [
    due.filter((x) => x < '2026-07-14T18:00').length, due.filter((x) => x >= '2026-07-14T18:00' && x < '2026-07-15T00:00').length,
    due.filter((x) => x >= '2026-07-15T00:00' && x < '2026-07-15T05:00').length, due.filter((x) => x >= '2026-07-15T05:00').length,
  ], [2, 129, 16, 44]);
}

// P17: AI reading of the inbound texts
const rd = data.summary.reading!;
expect('reading: texts, valid, unread texts, lane changes', [rd.texts, rd.valid, rd.texts_unread.length, rd.lane_changes.length], [445, 445, 0, 0]);
expect('reading: findings both / rules only / reading only', [rd.agreement.both, rd.agreement.rules_only, rd.agreement.ai_only], [432, 28, 22]);
const inboundWithText = data.work_items.flatMap((w) => w.timeline).filter((e) => e.kind === 'message' && e.direction === 'inbound' && e.body);
expect('reading: every inbound message with text carries a reading', inboundWithText.filter((e) => (e as { reading?: { status: string } }).reading?.status !== 'read').length, 0);

console.log(failures ? `\n${failures} check(s) FAILED` : '\nAll checks passed');
process.exit(failures ? 1 : 0);
