/** The numbers behind How it works (SPEC 16.1): findings, the evidence charts and the flag filter of chart d. */
import { describe, expect, it } from 'vitest';
import { findings } from '../src/domain/findings';
import { draftFlagRanking, INTAKE_CHANNELS, intakePerHour, queueFlow } from '../src/domain/evidence';
import { parseFilters, passes } from '../src/domain/filters';
import { workPlan } from '../src/domain/steps';
import { loadData } from './support/data';

const data = loadData();
const plan = workPlan(data.rules.thresholds);

describe('findings (F1–F11)', () => {
  it('agree with the summary and with each other', () => {
    const f = findings(data);
    expect(f.claims - f.duplicatesMerged).toBe(f.workItems);
    expect(f.storm + f.older).toBe(f.workItems);
    expect(f.safetySimple + f.safetyWithMore).toBe(data.summary.lanes.safety.work_items);
    expect(f.dueBySnapshotMidnight + f.overnight).toBe(f.firstReplies);
    expect(f.firstReplies).toBe(f.storm);
    expect(f.hardToday.map((d) => d.title)).toHaveLength(3);
    expect(f.openQuestions).toBe(data.summary.question_clusters.reduce((n, c) => n + c.count, 0));
    expect(f.biggestPlace?.count).toBeGreaterThan(1);
  });
});

describe('chart b: storm intake per hour', () => {
  it('counts every storm claim once, by channel', () => {
    const b = intakePerHour(data);
    const sum = INTAKE_CHANNELS.reduce((n, c) => n + b.byChannel[c].reduce((x, y) => x + y, 0), 0);
    expect(sum).toBe(b.total);
    expect(INTAKE_CHANNELS.reduce((n, c) => n + b.totals[c], 0)).toBe(b.total);
    expect(b.hours.every((h, i) => i === 0 || h - b.hours[i - 1]! === 60)).toBe(true);
  });
});

describe('chart c: where the claims go', () => {
  it('splits the claims into merged reports and work items, and the work items into the steps', () => {
    const c = queueFlow(data, plan);
    const into = (target: string) => c.links.filter((l) => l.target === target).reduce((n, l) => n + l.value, 0);
    const outOf = (source: string) => c.links.filter((l) => l.source === source).reduce((n, l) => n + l.value, 0);
    expect(outOf('claims')).toBe(data.summary.queue.claims);
    expect(outOf('items')).toBe(into('items'));
    expect(c.nodes.filter((n) => n.step).every((n) => into(n.id) === n.value)).toBe(true);
  });
});

describe('chart d: why the AI drafts are blocked', () => {
  it('ranks the flags, folds the rest into Other, and each bar opens the cases with that flag', () => {
    const d = draftFlagRanking(data, 10);
    const all = Object.values(data.summary.pending_drafts.flag_counts).reduce((n, c) => n + c, 0);
    expect(d.bars).toHaveLength(10);
    expect(d.bars.reduce((n, b) => n + b.count, 0) + d.other).toBe(all);
    expect(d.bars.every((b, i) => i === 0 || d.bars[i - 1]!.count >= b.count)).toBe(true);
    const top = d.bars[0]!;
    const items = data.work_items.filter((it) => passes(it, { step: 'today', status: 'ready', nextDue: null }, parseFilters(new URLSearchParams(`flag=${top.id}`))));
    const drafts = items.flatMap((it) => it.ai_drafts).filter((dr) => dr.flags.some((f) => f.id === top.id)).length;
    expect(drafts).toBe(top.count);
  });
});
