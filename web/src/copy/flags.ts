/**
 * Short names of the check flags, for counts and lists (the AI drafts tile, How it works). Each flag on a text keeps
 * its own full message from the check; these names only summarise. Flags for unsupported promises take their label
 * from rules.json (`checks.unsupported_promises`), so a new promise pattern needs no change here.
 */
import type { CheckPatterns } from '../domain/types';

const FLAG_NAMES: Record<string, string> = {
  AMOUNT: 'Names an amount',
  ASKS_FOR_PHOTOS_AGAIN: 'Asks for photos that already arrived',
  ASKS_CERTIFICATE_AGAIN: 'Asks again for a certificate',
  ASKS_POLICE_REF_AGAIN: 'Asks again for the police reference',
  ASKS_LOCATION_AGAIN: 'Asks again where the car is',
  ASKS_SKETCH_AGAIN: 'Asks again for a sketch',
  CALLBACK_REQUESTED: 'The customer asked for a call',
  COVER_STATEMENT: 'Confirms cover too early (R1)',
  COVER_WITHOUT_POLICY: 'Confirms cover without a policy (R1)',
  COVER_WRONG: 'Confirms cover the policy does not give (R1)',
  DEDUCTIBLE_IGNORED: 'Ignores the deductible (R1)',
  DEFERS_DEADLINE: 'Puts off a hard deadline',
  DRIVE_WARNING_WITHOUT_GLASS: 'Warns not to drive without broken glass',
  DUPLICATE: 'Replies on a duplicate claim (R4)',
  FAULT_TALK: 'Discusses fault (R2)',
  INJURY_IGNORED: 'Ignores a possible injury (R2)',
  INTAKE_CONFLICT: 'Contradicts the intake form',
  ITEMS_COVERED: 'Says items inside the car are covered',
  KLARSICHT_MISSING: "Doesn't offer Klarsicht Autoglas (R5)",
  LINK_UNCONFIRMED: 'Policy link not confirmed yet (D-11)',
  MOBILITY_STATEMENT: 'Talks about a rental car',
  NOT_COVERED_STATEMENT: 'Says something is not covered',
  NO_COST_WITHOUT_POLICY: 'Promises no cost without a policy (R1)',
  NO_DRIVE_WARNING: "Doesn't say not to drive (R5)",
  OPEN_SLOT: 'Still has a part for Lena to fill in',
  STALE_WORDING: 'Outdated wording',
  THIRD_PARTY_RECIPIENT: 'Addressed to a third party',
  TONE: 'Tone',
  UNANSWERED_QUESTIONS: 'Leaves a question unanswered',
  VULNERABLE_CUSTOMER: 'Vulnerable customer: call instead',
};

/** The short name of a flag: the rules' label for a promise, else the name above, else the id in words. */
export function flagName(id: string, checks?: CheckPatterns): string {
  const promise = checks?.unsupported_promises.find((p) => p.id === id);
  if (promise) return promise.label;
  return FLAG_NAMES[id] ?? id.toLowerCase().replaceAll('_', ' ');
}

/** True if the flag has a written name (a test keeps every flag in the data covered). */
export const hasFlagName = (id: string, checks?: CheckPatterns): boolean =>
  id in FLAG_NAMES || Boolean(checks?.unsupported_promises.some((p) => p.id === id));
