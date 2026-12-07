/** Live checks (SPEC 14.4): parity with the pipeline on every text it checked, and the [[LENA]] slots (P4, D6). */
import { describe, expect, it } from 'vitest';
import { checkText, contextFor, stripResendR1Flags } from '../src/domain/checks';
import { applyAnswer, openSlotCount, parseSlots } from '../src/domain/placeholders';
import { toMin } from '../src/domain/time';
import { loadData } from './support/data';

const data = loadData();
const items = data.work_items;
const now = toMin(data.meta.snapshot_at);
const { checks, intents } = data.rules;

describe('live checks: parity with Python', () => {
  it('flags every AI draft exactly as the pipeline did', () => {
    const mismatches: string[] = [];
    for (const it of items)
      for (const d of it.ai_drafts) {
        const ts = checkText(d.text, contextFor(data, it, d.claim_id, now), checks, intents)
          .map((f) => f.id).filter((id) => id !== 'OPEN_SLOT').sort();
        const py = d.flags.filter((f) => !f.gate).map((f) => f.id).sort();
        if (JSON.stringify(ts) !== JSON.stringify(py)) mismatches.push(`${d.draft_id}: ts=${ts} py=${py}`);
      }
    expect(mismatches).toEqual([]);
  });

  it('flags every suggested customer reply exactly as the pipeline did (gates are lifted in the app)', () => {
    const mismatches: string[] = [];
    for (const it of items)
      for (const m of it.suggested_messages) {
        if (!m.check || m.to !== 'customer') continue;
        let live = checkText(m.text, contextFor(data, it, it.master_claim_id, now), checks, intents);
        // Pipeline strips R1 flags on a resend of Lena's own message; match that here.
        if (m.origin === 'resend_of_lena_message') live = stripResendR1Flags(live);
        const ts = live.map((f) => f.id).filter((id) => id !== 'OPEN_SLOT').sort();
        const py = m.check.flags.filter((f) => !f.gate).map((f) => f.id).sort();
        if (JSON.stringify(ts) !== JSON.stringify(py)) mismatches.push(`${it.id}: ts=${ts} py=${py}`);
      }
    expect(mismatches).toEqual([]);
  });
});

describe('slots and answer once', () => {
  it('finds a slot in every message the pipeline marked with placeholders', () => {
    const customer = items.flatMap((it) => it.suggested_messages.filter((m) => m.to === 'customer'));
    expect(customer.filter((m) => openSlotCount(m.text) > 0).length).toBe(customer.filter((m) => m.placeholders.length > 0).length);
  });

  it('fills only the slots of its question type', () => {
    const sample = 'Hello,\n\n[[LENA#flat_amount: Customer asked about a flat amount.]]\n\n[[LENA#premium: Will my premium go up?]]\n\nKind regards';
    const filled = applyAnswer(sample, 'flat_amount', 'We pay what Dekra assesses; there is no flat amount.');
    expect(parseSlots(filled).map((s) => s.key)).toEqual(['premium']);
  });
});
