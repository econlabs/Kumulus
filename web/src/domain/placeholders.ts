/**
 * [[LENA: …]] slots in suggested replies (P4 adds the question type as a key: [[LENA#flat_amount: …]]).
 * Answer once (decision D6): one approved answer fills every open slot with that key.
 */

const SLOT = /\[\[LENA(?:#([a-z_]+))?:\s*([\s\S]*?)\]\]/g;

export interface Slot {
  key: string | null;   // question type (intent id) or null for a free instruction
  prompt: string;       // what Lena has to decide, incl. the customer's quote
  start: number;
  end: number;
}

export function parseSlots(text: string): Slot[] {
  return [...text.matchAll(SLOT)].map((m) => ({
    key: m[1] ?? null,
    prompt: (m[2] ?? '').trim(),
    start: m.index ?? 0,
    end: (m.index ?? 0) + m[0].length,
  }));
}

export const openSlotCount = (text: string): number => parseSlots(text).length;

/** Replace one slot. An empty value removes the slot and the blank line it leaves. */
export function fillSlot(text: string, slot: Slot, value: string): string {
  const before = text.slice(0, slot.start);
  const after = text.slice(slot.end);
  if (value.trim()) return before + value.trim() + after;
  return (before.replace(/\n\n$/, '\n') + after.replace(/^\n/, '')).replace(/\n{3,}/g, '\n\n');
}

/** Fill every open slot with this key, right to left so offsets stay valid. */
export function applyAnswer(text: string, key: string, answer: string): string {
  return parseSlots(text)
    .filter((s) => s.key === key)
    .reverse()
    .reduce((t, s) => fillSlot(t, s, answer), text);
}

/** A slot's prompt split for the screen: the customer's question, a note for Lena, and a suggested answer. */
export interface SlotParts {
  /** The customer's words, from 'Customer asked: "…"', or null. */
  asked: string | null;
  /** The answer the pipeline suggests, from "Suggested: '…'" or "e.g. '…'", or null. */
  suggestion: string | null;
  /** What is left: a note on what to decide ("This policy has no mobility cover …", "next step"). */
  note: string;
}

/**
 * Split a slot's prompt (as the pipeline writes it) so the case can show the question, the note and the suggestion
 * on their own, and put the suggestion into the field ready to take over (Max, 7 Dec).
 */
export function slotParts(prompt: string): SlotParts {
  let rest = prompt.trim();
  let asked: string | null = null;
  const q = /^Customer asked:\s*"([^"]*)"\s*/.exec(rest);
  if (q) {
    asked = q[1] ?? null;
    rest = rest.slice(q[0].length);
  }
  let suggestion: string | null = null;
  // Greedy to the last quote: a suggestion may hold apostrophes ("don't").
  const s = /(?:Suggested:|e\.g\.)\s*'([\s\S]*)'\s*\.?\s*$/.exec(rest);
  if (s) {
    suggestion = s[1] ?? null;
    rest = rest.slice(0, s.index).trim().replace(/[,:]$/, '').trim();
  }
  return { asked, suggestion, note: rest };
}
