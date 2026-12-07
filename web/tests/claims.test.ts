/** The Claims pane's rules on the real data: row status, filters, the buttons a case shows, holds (SPEC 10, 11). */
import { describe, expect, it } from 'vitest';
import { customerMessage, applyingFlags } from '../src/domain/caseState';
import { makeLiveCheck, rowStatus as statusWith } from '../src/domain/reply';
import { NO_FILTERS, parseFilters, passes } from '../src/domain/filters';
import { caseButtons } from '../src/domain/caseButtons';
import { deadlinesBefore, holdProblem } from '../src/domain/hold';
import { stepOf, workPlan } from '../src/domain/steps';
import { groupItems, ON_HOLD_GROUP } from '../src/domain/grouping';
import { EMPTY_WORKSPACE, type WorkspaceView } from '../src/domain/workspace';
import { toMin } from '../src/domain/time';
import { clockAt, loadData } from './support/data';

const data = loadData();
const items = data.work_items;
const byId = new Map(items.map((it) => [it.id, it]));
const at0745 = clockAt('2026-07-14T07:45');
const countBy = <T,>(xs: T[], f: (x: T) => string) =>
  xs.reduce<Record<string, number>>((acc, x) => ((acc[f(x)] = (acc[f(x)] ?? 0) + 1), acc), {});
const live = makeLiveCheck(data, at0745.now);
const rowStatus = (it: (typeof items)[number], ws: WorkspaceView, done: boolean) => statusWith(it, ws, done, live);
const withLinks = (links: [string, 'confirmed' | 'rejected'][]): WorkspaceView => ({ ...EMPTY_WORKSPACE, links: new Map(links) });

describe('row status (10.2)', () => {
  it('makes exactly the batch replies ready among the storm replies', () => {
    const status = countBy(items, (it) => rowStatus(it, EMPTY_WORKSPACE, false));
    expect(status.ready).toBeGreaterThanOrEqual(58);
    expect(items.filter((it) => it.lane === 'batch').every((it) => rowStatus(it, EMPTY_WORKSPACE, false) === 'ready')).toBe(true);
  });

  it('blocks a gated reply until Lena confirms the link (D-11)', () => {
    const gated = items.find((it) => it.sub_lane === 'confirm_link')!;
    expect(rowStatus(gated, EMPTY_WORKSPACE, false)).toBe('blocked');
    const confirmed = withLinks(gated.unconfirmed_links.map((c) => [c, 'confirmed']));
    expect(applyingFlags(customerMessage(gated)!.check!.flags, gated, confirmed).some((f) => f.id === 'LINK_UNCONFIRMED')).toBe(false);
    expect(rowStatus(gated, confirmed, false)).toBe('ready');
  });

  it('needs Lena again when she rejects the link (I18)', () => {
    const gated = items.find((it) => it.sub_lane === 'confirm_link')!;
    expect(rowStatus(gated, withLinks([[gated.unconfirmed_links[0]!, 'rejected']]), false)).toBe('needs_you');
    expect(gated.link_rejected_reply?.text).toContain('policy number');
  });
});

describe('filters (10.4)', () => {
  const facts = (id: string) => ({ step: stepOf(byId.get(id)!, at0745), status: rowStatus(byId.get(id)!, EMPTY_WORKSPACE, false), nextDue: null });
  const count = (query: string) => items.filter((it) => passes(it, facts(it.id), parseFilters(new URLSearchParams(query)))).length;

  it('opens exactly what the Overview tiles count', () => {
    expect([count('tag=must_not_drive'), count('tag=injury'), count('tag=callback'), count('tag=confirm_link'), count('tag=lawyer')]).toEqual([46, 1, 26, 11, 4]);
    expect(count('step=batch')).toBe(58);
  });

  it('combines filters and finds by plate with or without spaces', () => {
    expect(count('step=safety&channel=whatsapp')).toBeLessThan(41);
    const plate = items.find((it) => it.policy?.plate)!.policy.plate;
    expect(count(`q=${encodeURIComponent(plate.replace(/[\s-]/g, ''))}`)).toBeGreaterThanOrEqual(1);
    expect(items.every((it) => passes(it, facts(it.id), NO_FILTERS))).toBe(true);
  });

  it('filters by reply channel, cover and district, the former grouping tabs (I26)', () => {
    expect([count('channel=app'), count('channel=email'), count('channel=whatsapp'), count('channel=sms')]).toEqual([157, 53, 26, 13]);
    expect([count('coverage=Teilkasko'), count('coverage=Vollkasko'), count('coverage=Haftpflicht')]).toEqual([108, 112, 29]);
    expect([count('district=Riem'), count('district=Isarvorstadt'), count('district=Riem,Laim')]).toEqual([41, 27, 58]);
  });
});

describe('the buttons of a case (11.2)', () => {
  const buttons = (id: string, ws = EMPTY_WORKSPACE) => {
    const it = byId.get(id)!;
    return caseButtons({ it, ws, step: stepOf(it, at0745), hasOpenDeadline: true, rules: data.rules.workspace, thresholds: data.rules.thresholds });
  };

  it('offers the Reparaturfreigabe, enabled because the estimate is within 10 % (R3), meeting its deadline', () => {
    const approval = buttons('KS-26-104234').find((b) => b.id === 'handover' && b.team === 'workshop');
    expect(approval).toMatchObject({ disabled: null, deadlineKind: 'repair_approval', sentAt: null });
  });

  it('offers the Personenschaden handover and the rental extension on their cases', () => {
    const injury = items.find((it) => it.deadlines.some((d) => d.kind === 'personenschaden_handover'))!;
    const rental = items.find((it) => it.deadlines.some((d) => d.kind === 'rental_limit'))!;
    expect(buttons(injury.id).find((b) => b.id === 'handover' && b.team === 'personenschaden')).toMatchObject({ deadlineKind: 'personenschaden_handover' });
    expect(buttons(rental.id).find((b) => b.id === 'handover' && b.team === 'team_lead')).toMatchObject({ deadlineKind: 'rental_limit' });
  });

  it('answers the lawyer at the address of the letter (I10) and confirms links (D-11)', () => {
    const lawyer = items.find((it) => it.deadlines.some((d) => d.kind === 'lawyer_response'))!;
    expect(buttons(lawyer.id).find((b) => b.id === 'lawyer')).toMatchObject({ id: 'lawyer' });
    expect((buttons(lawyer.id).find((b) => b.id === 'lawyer') as { recipient: string | null }).recipient).toBeTruthy();
    const gated = items.find((it) => it.unconfirmed_links.length)!;
    expect(buttons(gated.id).filter((b) => b.id === 'link')).toHaveLength(gated.unconfirmed_links.length);
  });

  it('offers "Not the same damage" on merged cases and "Checked" in step 7', () => {
    const merged = items.find((it) => it.duplicate_claim_ids.length)!;
    expect(buttons(merged.id).some((b) => b.id === 'split')).toBe(true);
    const quiet = items.find((it) => it.lane === 'no_action')!;
    expect(buttons(quiet.id).some((b) => b.id === 'checked')).toBe(true);
  });
});

describe('on hold (I18)', () => {
  it('needs a reason and a date after now', () => {
    expect(holdProblem(null, 'x', at0745)).toMatch(/date/);
    expect(holdProblem(toMin('2026-07-14T07:00'), 'x', at0745)).toMatch(/after/);
    expect(holdProblem(toMin('2026-07-15T08:00'), ' ', at0745)).toMatch(/why/);
    expect(holdProblem(toMin('2026-07-15T08:00'), 'Customer abroad', at0745)).toBeNull();
  });

  it('names the deadlines a hold would otherwise hide', () => {
    const it = byId.get('KS-26-104234')!;
    expect(deadlinesBefore(it, toMin('2026-07-15T08:00'), () => false).map((d) => d.kind)).toContain('repair_approval');
  });

  it('moves a held item into "On hold", unless a deadline pulls it into step 1', () => {
    const plan = workPlan(data.rules.thresholds);
    const batch = items.find((it) => it.lane === 'batch')!;
    const today = items.find((it) => it.lane === 'today')!;
    const held = new Set([batch.id, today.id]);
    const groups = groupItems(items, 'plan', 'urgency', at0745, plan, { onHold: (it) => held.has(it.id) });
    expect(groups.at(-1)?.id).toBe(ON_HOLD_GROUP);
    expect(groups.at(-1)?.items.map((it) => it.id)).toEqual([batch.id]);
  });
});
