/**
 * Live checks (SPEC 14.4, decision E3): a TypeScript port of the pipeline's text checks
 * (prep/kumulus_prep/checks/rules.py, `check_draft`), run while Lena edits a reply.
 *
 * The patterns are not copied: they come from rules.json via the JSON (P6), so Python and the app read the same
 * phrase lists. The parity test (tests/domain.test.ts) runs this port on every text the pipeline checked.
 */
import type { CheckPatterns, Cover, Flag, IntentSpec, KumulusData, MessageCategory, Severity, Signals, Verdict, WorkItem } from './types';
import { toMin, type Minutes } from './time';

const cache = new Map<string, RegExp>();
/** Python compiles with IGNORECASE | MULTILINE; the JS equivalent is 'im'. */
export function rx(pattern: string): RegExp {
  let r = cache.get(pattern);
  if (!r) {
    r = new RegExp(pattern, 'im');
    cache.set(pattern, r);
  }
  return r;
}

export function firstMatch(patterns: string[], text: string | null | undefined): RegExpExecArray | null {
  if (!text) return null;
  for (const p of patterns) {
    const m = rx(p).exec(text);
    if (m) return m;
  }
  return null;
}

/** Sentence-ish context around a match (same as util.snippet). */
export function snippet(text: string, m: RegExpExecArray | null, width = 70): string {
  if (!m) return '';
  const mStart = m.index;
  const mEnd = m.index + m[0].length;
  let start = Math.max(0, mStart - width);
  let end = Math.min(text.length, mEnd + width);
  const region = text.slice(start, mStart);
  const left = Math.max(region.lastIndexOf('.'), region.lastIndexOf('\n'));
  if (left !== -1) start = start + left + 1;
  const right = [text.indexOf('.', mEnd), text.indexOf('\n', mEnd)].filter((i) => i !== -1 && i < end);
  if (right.length) end = Math.min(...right) + 1;
  return text.slice(start, end).split(/\s+/).filter(Boolean).join(' ');
}

export interface CheckContext {
  claimId: string;
  master: string;
  isDuplicate: boolean;
  policyId: string | null;
  eventType: string;
  coverage: Cover | null;
  coversEvent: boolean | null;
  deductible: number | null;
  deductibleKind: string | null;
  mobilityCover: 'yes' | 'no' | null;
  signals: Signals;
  hardDeadlinesToday: { rule: string; title: string; due_at: string }[];
  weekday: number;  // 0 = Monday … 6 = Sunday (Python's weekday())
}

/** Same as checks/context.py (draft_context + coverage_context), for a claim of this work item. */
export function contextFor(data: KumulusData, it: WorkItem, claimId: string, now: Minutes): CheckContext {
  const cov = data.rules.coverage as {
    event_requires: Record<string, Cover>; levels: Record<Cover, number>; deductible_field: Record<Cover, string | null>;
  };
  const event = data.claims[claimId]?.event_type ?? it.event_type;
  const required = cov.event_requires[event] ?? null;
  const policy = it.policy;
  const field = required ? cov.deductible_field[required] : null;
  const endOfDay = (Math.floor(now / 1440) + 1) * 1440;
  return {
    claimId,
    master: it.master_claim_id,
    isDuplicate: claimId !== it.master_claim_id,
    policyId: policy?.policy_id ?? null,
    eventType: event,
    coverage: policy?.coverage ?? null,
    coversEvent: policy && required ? cov.levels[policy.coverage] >= cov.levels[required] : null,
    deductible: policy && field ? (policy[field as keyof typeof policy] as number) : null,
    deductibleKind: field ? required : null,
    mobilityCover: policy?.mobility_cover ?? null,
    signals: it.signals,
    hardDeadlinesToday: it.deadlines.filter((d) => d.hard && toMin(d.due_at) < endOfDay),
    weekday: (Math.floor(now / 1440) + 3) % 7, // 1970-01-01 was a Thursday (weekday 3)
  };
}

const SEVERITY_ORDER: Record<Severity, number> = { block: 0, warn: 1, info: 2 };

/** Why the facts don't back a rental-car offer, or null if they do (as rules.py _rental_problem). */
function rentalProblem(ctx: CheckContext, conditional: boolean): string | null {
  if (ctx.mobilityCover === 'no') return 'the policy has no mobility cover';
  if (ctx.mobilityCover !== 'yes') return 'the mobility cover is unknown (no policy linked)';
  if (ctx.coversEvent === false) return "the damage itself isn't covered, so a rental car isn't either";
  const sig = ctx.signals;
  if (!(sig.must_not_drive || sig.drivable === 'no' || conditional))
    return "nothing says the car can't be driven; mobility cover only pays while it can't, for up to 14 days";
  return null;
}

export function checkText(text: string, ctx: CheckContext, C: CheckPatterns, intents: IntentSpec[]): Flag[] {
  const flags: Flag[] = [];
  const add = (id: string, severity: Severity, rule: string, message: string, evidence: string | null = null) =>
    flags.push({ id, severity, rule, message, evidence });
  const sig = ctx.signals;
  const docs = sig.docs;
  // A [[LENA: …]] slot is an instruction to Lena, not text the customer reads: the rules check the text around it
  // (7 Dec, as in the pipeline). Only the open-question check and the open-slot count read the full text.
  const full = text ?? '';
  text = full.replace(/\[\[LENA(?:#[a-z_]+)?:[\s\S]*?\]\]/g, ' ');

  const cover = firstMatch(C.cover_statement, text);
  const negative = firstMatch(C.negative_cover, text);
  const noCost = firstMatch(C.no_cost_promise, text);
  const amount = firstMatch(C.amount, text);

  if (ctx.isDuplicate)
    add('DUPLICATE', 'block', 'R4', `Second report of the same damage. Merge it into ${ctx.master} and reply once there.`);

  // R1: cover and amounts
  if (cover) {
    const ev = snippet(text, cover);
    if (ctx.policyId === null) add('COVER_WITHOUT_POLICY', 'block', 'R1', 'Confirms cover although no policy is linked to the claim.', ev);
    else if (ctx.coversEvent === false)
      add('COVER_WRONG', 'block', 'R1',
        `Confirms cover, but a ${ctx.coverage} policy does not pay for ${ctx.eventType.toLowerCase()} damage to the policyholder's own car.`, ev);
    else add('COVER_STATEMENT', 'block', 'R1',
      "Confirms cover before anyone has checked policy and damage (R1). Above EUR 2,000 the assessor's report must come first.", ev);
    for (const sentence of text.split(/(?<=[.!?])\s+/)) {
      if (/laptop|items|belongings|sunglasses/i.test(sentence) && firstMatch(C.cover_statement, sentence) && !firstMatch(C.negative_cover, sentence)) {
        add('ITEMS_COVERED', 'block', 'Handbook', 'Items inside the car are not covered by car insurance (Hausratversicherung).', sentence);
        break;
      }
    }
  }
  if (noCost) {
    const ev = snippet(text, noCost);
    if (ctx.policyId && ctx.deductible)
      add('DEDUCTIBLE_IGNORED', 'block', 'R1', `Promises the customer pays nothing, but the ${ctx.deductibleKind} deductible is EUR ${ctx.deductible}.`, ev);
    else if (ctx.policyId === null)
      add('NO_COST_WITHOUT_POLICY', 'block', 'R1', 'Promises the customer pays nothing although no policy is linked.', ev);
  }
  if (negative) add('NOT_COVERED_STATEMENT', 'warn', 'R1', 'Tells the customer something is not covered. Lena decides and words this.', snippet(text, negative));
  if (amount) add('AMOUNT', 'warn', 'R1', "Names an amount. Check it against the policy, invoice or assessor's report.", snippet(text, amount));

  // Promises the handbook does not back
  for (const spec of C.unsupported_promises) {
    const m = rx(spec.pattern).exec(text);
    if (m) add(spec.id, 'block', 'Handbook', spec.label, snippet(text, m));
  }
  // MOB (7 Dec): only an offer the facts don't back, sentence by sentence; a refusal or a correct offer is fine.
  for (const sentence of text.split(/(?<=[.!?])\s+/)) {
    const mob = firstMatch(C.mobility_statement, sentence);
    if (!mob || firstMatch(C.rental_refused, sentence)) continue;
    const problem = rentalProblem(ctx, Boolean(firstMatch(C.rental_condition, sentence)));
    if (problem) {
      add('MOBILITY_STATEMENT', 'warn', 'MOB', `Offers a rental car, but ${problem}.`, snippet(sentence, mob));
      break;
    }
  }

  // R5: broken glass or water
  if (sig.must_not_drive) {
    if (!firstMatch(C.drive_warning, text))
      add('NO_DRIVE_WARNING', 'block', 'R5', "Glass is broken or water got in, but the draft doesn't tell the customer not to drive.", sig.glass_evidence ?? sig.water_evidence);
    if (!firstMatch(C.klarsicht, text))
      add('KLARSICHT_MISSING', 'warn', 'R5', "Doesn't offer the glass partner Klarsicht Autoglas, which repairs at the customer's address.");
    if (sig.intake_conflict) add('INTAKE_CONFLICT', 'warn', 'R5', sig.intake_conflict);
  } else if (firstMatch(C.drive_warning, text)) {
    add('DRIVE_WARNING_WITHOUT_GLASS', 'warn', 'R5', 'Tells the customer not to drive although no broken glass or water was reported.');
  }

  // R2: possible injury
  if (sig.injury) {
    if (!firstMatch(C.injury_handover, text))
      add('INJURY_IGNORED', 'block', 'R2', 'A person may be hurt: hand the claim to the Personenschaden team; the draft ignores this.', sig.injury_evidence);
    if (firstMatch(C.fault_talk, text)) add('FAULT_TALK', 'block', 'R2', 'Discusses fault although a person may be hurt.');
  }

  // Asking for things the customer already sent, or Lena already asked for
  const asks: [keyof CheckPatterns, string, boolean, string][] = [
    ['asks_photos', 'ASKS_FOR_PHOTOS_AGAIN', docs.photos >= 1, `${docs.photos} photo(s) already arrived`],
    ['asks_location', 'ASKS_LOCATION_AGAIN', sig.location_given, 'the customer already said where the car is'],
    ['asks_police_ref', 'ASKS_POLICE_REF_AGAIN', Boolean(docs.police_ref), `the customer already sent reference ${docs.police_ref}`],
    ['asks_game_certificate', 'ASKS_CERTIFICATE_AGAIN', Boolean(docs.game_certificate), 'the customer already sent the game certificate'],
    ['asks_sketch', 'ASKS_SKETCH_AGAIN', Boolean(docs.sketch), 'the customer already sent the sketch'],
  ];
  // A clause that thanks for or confirms what arrived ("Thank you for the sketch") asks for nothing (7 Dec); only the
  // clause goes, up to the next comma or end of sentence, so "Thank you for reporting it, please send photos" asks.
  const asking = C.acknowledges_receipt.reduce((t, p) => t.replace(new RegExp(`(?:${p})[^,;.!?\\n]*`, 'gi'), ' '), text);
  for (const [key, id, provided, why] of asks) {
    if (!firstMatch(C[key] as string[], asking)) continue;
    if (provided) add(id, 'warn', 'Quality', `Asks again although ${why}.`);
    else if (sig.open_asks.includes(key))
      add(id, 'warn', 'Quality', `Repeats the question Lena already sent on ${(sig.last_outbound?.at ?? '').replace('T', ' ')}; the customer hasn't answered yet.`);
  }

  // Open questions: a [[LENA: …]] slot that quotes the question counts as handled
  const specs = new Map(intents.map((i) => [i.id, i]));
  const slotText = [...full.matchAll(/\[\[LENA(?:#[a-z_]+)?:([\s\S]*?)\]\]/g)].map((m) => m[1]).join(' ');
  const missing = sig.intents.filter((q) => !firstMatch(specs.get(q.id)?.draft_answers ?? [], full) && !slotText.includes(q.evidence));
  if (missing.length)
    add('UNANSWERED_QUESTIONS', 'warn', 'Quality', "Doesn't answer: " + missing.map((q) => `"${q.evidence}"`).join('; '));

  // Deadlines, recipients, tone
  const defer = firstMatch(C.defers_action, text);
  const hard = ctx.hardDeadlinesToday[0];
  if (defer && hard)
    add('DEFERS_DEADLINE', 'block', hard.rule, `Puts the matter off although "${hard.title}" is due ${hard.due_at.replace('T', ' ')}.`, snippet(text, defer));
  if (firstMatch(C.third_party_greeting, text))
    add('THIRD_PARTY_RECIPIENT', 'warn', 'Autonomy', 'Addressed to a workshop, lawyer or other third party. A human sends these.');
  const tone = firstMatch(C.tone, text);
  if (tone) add('TONE', 'warn', 'Quality', 'Over-familiar phrasing that Lena removed before.', snippet(text, tone));
  const weekend = firstMatch(C.weekend_words, text);
  if (weekend && ctx.weekday < 5)
    add('STALE_WORDING', 'warn', 'Quality', 'Mentions the weekend, but the reply goes out on a weekday.', snippet(text, weekend));
  if (sig.vulnerable)
    add('VULNERABLE_CUSTOMER', 'warn', 'Autonomy', `Customer said: "${sig.vulnerable}". Call rather than send an app/SMS request.`);
  else if (sig.callback_requested)
    add('CALLBACK_REQUESTED', 'warn', 'Autonomy', 'The customer asked for a call.');

  // New in the app: a reply must not leave with an open slot
  const open = [...full.matchAll(/\[\[LENA/g)].length;
  if (open) add('OPEN_SLOT', 'block', 'Quality', `${open} part(s) still need Lena's decision ([[LENA]]).`);

  return flags.sort((a, b) => SEVERITY_ORDER[a.severity] - SEVERITY_ORDER[b.severity]);
}

const categoryCache = new Map<string, RegExp>();

/** The category of a text: cover or amounts first, then rules.json checks.categories in order (as checks/verdict.py). */
export function classify(text: string, C: CheckPatterns): MessageCategory {
  if (firstMatch([...C.cover_statement, ...C.no_cost_promise, ...C.amount, ...C.negative_cover], text)) return 'coverage_or_amount';
  for (const { category, pattern } of C.categories) {
    let re = categoryCache.get(pattern);
    if (!re) categoryCache.set(pattern, (re = new RegExp(pattern, 'i')));
    if (re.test(text ?? '')) return category;
  }
  return 'other';
}

export function verdictOf(flags: Flag[]): Verdict {
  if (flags.some((f) => f.severity === 'block')) return 'block';
  if (flags.some((f) => f.severity === 'warn')) return 'review';
  return 'ok';
}

/**
 * A resend quotes Lena's own earlier message. R1 flags on that wording are not new promises (same set as
 * prep/kumulus_prep/checks/verdict.py RESEND_R1_FLAG_IDS).
 */
export const RESEND_R1_FLAG_IDS: ReadonlySet<string> = new Set([
  'COVER_STATEMENT',
  'COVER_WRONG',
  'COVER_WITHOUT_POLICY',
  'DEDUCTIBLE_IGNORED',
  'NO_COST_WITHOUT_POLICY',
  'AMOUNT',
  'NOT_COVERED_STATEMENT',
]);

/** Drop R1 cover/amount flags when the text is a resend of Lena's own message. */
export function stripResendR1Flags(flags: Flag[]): Flag[] {
  return flags.filter((f) => !RESEND_R1_FLAG_IDS.has(f.id));
}
