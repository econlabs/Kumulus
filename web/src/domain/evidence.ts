/**
 * The numbers behind the evidence charts of How it works (SPEC 16.1, charts b–d, moved from the Overview, I7):
 * the storm's intake per hour and channel, where the claims went, and why the AI drafts are blocked. All counted
 * from the pipeline's output.
 */
import type { KumulusData } from './types';
import type { Step } from './steps';
import { toMin, type Minutes } from './time';

/** The intake channels in their fixed order (the categorical colours follow this order, 17.4). */
export const INTAKE_CHANNELS = ['app', 'voice', 'email', 'whatsapp'] as const;
export type IntakeChannel = (typeof INTAKE_CHANNELS)[number];

export interface IntakePerHour {
  /** The start of each hour, from the storm's first claim to the snapshot. */
  hours: Minutes[];
  /** Claims per hour, one list per channel, aligned with `hours`. */
  byChannel: Record<IntakeChannel, number[]>;
  /** Claims per channel over the whole night. */
  totals: Record<IntakeChannel, number>;
  /** All storm claims. */
  total: number;
}

/** Chart b: the storm's claims by the hour they were opened and their intake channel. */
export function intakePerHour(data: KumulusData): IntakePerHour {
  const { event_type, event_date } = data.meta.storm;
  const storm = Object.values(data.claims).filter((c) => c.event_type === event_type && c.event_date === event_date);
  const opened = storm.map((c) => ({ at: toMin(c.opened_at), channel: c.channel as IntakeChannel }));
  const first = Math.floor(Math.min(...opened.map((o) => o.at)) / 60) * 60;
  const last = Math.floor(Math.max(toMin(data.meta.snapshot_at), ...opened.map((o) => o.at)) / 60) * 60;
  const hours: Minutes[] = [];
  for (let h = first; h <= last; h += 60) hours.push(h);
  const byChannel = Object.fromEntries(INTAKE_CHANNELS.map((c) => [c, hours.map(() => 0)])) as Record<IntakeChannel, number[]>;
  const totals = Object.fromEntries(INTAKE_CHANNELS.map((c) => [c, 0])) as Record<IntakeChannel, number>;
  for (const o of opened) {
    if (!(o.channel in byChannel)) continue;
    byChannel[o.channel][Math.floor((o.at - first) / 60)]! += 1;
    totals[o.channel] += 1;
  }
  return { hours, byChannel, totals, total: storm.length };
}

export interface FlowNode {
  id: string;
  label: string;
  value: number;
  /** The work-plan step a node stands for (a click opens Claims filtered to it), or null. */
  step: string | null;
}

export interface QueueFlow {
  nodes: FlowNode[];
  links: { source: string; target: string; value: number }[];
}

/**
 * Chart c: where the claims go. Claims split into merged second reports and work items; the work items go to the
 * steps of the work plan as the pipeline placed them at the snapshot (lane and sub-step).
 */
export function queueFlow(data: KumulusData, plan: Step[]): QueueFlow {
  const q = data.summary.queue;
  const perStep = plan.map((s) => ({
    step: s,
    value: data.work_items.filter((it) => it.lane === s.lane && (s.subLane ? it.sub_lane === s.subLane : true)).length,
  }));
  const nodes: FlowNode[] = [
    { id: 'claims', label: `${q.claims} claims`, value: q.claims, step: null },
    { id: 'merged', label: `${q.duplicate_claims_merged} second reports, merged`, value: q.duplicate_claims_merged, step: null },
    { id: 'items', label: `${q.work_items} work items`, value: q.work_items, step: null },
    ...perStep.filter((p) => p.value > 0).map((p) => ({ id: p.step.id, label: `${p.step.n} ${p.step.title}`, value: p.value, step: p.step.id })),
  ];
  const links = [
    { source: 'claims', target: 'merged', value: q.duplicate_claims_merged },
    { source: 'claims', target: 'items', value: q.work_items },
    ...perStep.filter((p) => p.value > 0).map((p) => ({ source: 'items', target: p.step.id, value: p.value })),
  ];
  return { nodes, links };
}

export interface FlagBar {
  id: string;
  count: number;
  /** The rule the flag enforces (R1 …) and whether it blocks, from the drafts it was raised on. */
  rule: string;
  severity: 'block' | 'warn' | 'info';
}

/** Chart d: how often each flag is raised on the pending AI drafts, the top ones and the rest as "Other". */
export function draftFlagRanking(data: KumulusData, top = 10): { bars: FlagBar[]; other: number; drafts: number } {
  const meta = new Map<string, { rule: string; severity: FlagBar['severity'] }>();
  for (const it of data.work_items) for (const d of it.ai_drafts) for (const f of d.flags) if (!meta.has(f.id)) meta.set(f.id, { rule: f.rule, severity: f.severity });
  const ranked = Object.entries(data.summary.pending_drafts.flag_counts).sort((a, b) => b[1] - a[1]);
  const bars = ranked.slice(0, top).map(([id, count]) => ({ id, count, rule: meta.get(id)?.rule ?? '', severity: meta.get(id)?.severity ?? 'warn' }));
  const other = ranked.slice(top).reduce((n, [, c]) => n + c, 0);
  return { bars, other, drafts: data.summary.pending_drafts.total };
}
