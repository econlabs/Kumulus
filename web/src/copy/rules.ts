/**
 * Plain names of the rules a check refers to (R1 … R7, MOB, and the app's own kinds), so a flag reads as
 * "Mobility cover (MOB): …" instead of a bare code (Max, 7 Dec: "what is Quality, what is MOB?").
 */
const NAMES: Record<string, string> = {
  R1: 'Cover and amounts',
  R2: 'Possible injury',
  R3: 'Repair approval',
  R4: 'One reply per damage',
  R5: 'Broken glass or water',
  R6: 'Dekra assessment',
  R7: 'Reply within a working day',
  MOB: 'Mobility cover',
  'D-11': 'Policy link',
  Handbook: 'Handbook',
  Quality: 'Reply quality',
  Autonomy: 'A person must send it',
};

/** "Mobility cover (MOB)", "Reply quality"; an unknown code stays as it is. */
export function ruleName(rule: string): string {
  const name = NAMES[rule];
  if (!name) return rule;
  return /^(R\d|MOB|D-\d+)$/.test(rule) ? `${name} (${rule})` : name;
}
