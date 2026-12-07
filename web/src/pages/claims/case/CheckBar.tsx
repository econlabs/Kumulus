/**
 * The live check of the reply (14.4), in two groups with a sentence each (Max, 7 Dec: "Blocked (1)" with codes like
 * Quality and MOB said nothing): "Can't be sent yet" holds what must be fixed first, "Please check" what doesn't stop
 * the reply but should be read. Every line names its rule in words (copy/rules.ts), and an open slot points to the
 * box above instead of quoting [[LENA]].
 */
import { CircleCheck, OctagonAlert, TriangleAlert } from 'lucide-react';
import type { Flag } from '../../../domain/types';
import type { LiveCheck } from './useLiveCheck';
import { ruleName } from '../../../copy/rules';
import styles from './CheckBar.module.css';

/** The sentence for a flag; an open slot points to "Your input is required". */
function sentence(f: Flag): string {
  if (f.id === 'OPEN_SLOT') {
    const n = Number(/(\d+)/.exec(f.message)?.[1] ?? 1);
    return `Fill in the ${n === 1 ? 'part' : `${n} parts`} under "Your input is required" first.`;
  }
  return f.message;
}

function Group({ kind, flags }: { kind: 'block' | 'warn'; flags: Flag[] }) {
  if (flags.length === 0) return null;
  const Icon = kind === 'block' ? OctagonAlert : TriangleAlert;
  return (
    <div className={`${styles.group} ${kind === 'block' ? styles.blocked : styles.needs_input}`}>
      <p className={styles.head}>
        <Icon size={18} strokeWidth={2} aria-hidden="true" />
        {kind === 'block' ? `Can't be sent yet (${flags.length})` : `Please check (${flags.length})`}
      </p>
      <p className={styles.lead}>
        {kind === 'block' ? 'Fix these first; the send button stays off until they are gone.' : "These don't stop the reply, but read them before you send."}
      </p>
      <ul className={styles.flags}>
        {flags.map((f, i) => (
          <li key={`${f.id}-${i}`}>
            {f.id !== 'OPEN_SLOT' && <strong className={styles.rule}>{ruleName(f.rule)}: </strong>}
            {sentence(f)}
            {f.evidence && f.id !== 'OPEN_SLOT' && <q className={styles.evidence}>{f.evidence}</q>}
          </li>
        ))}
      </ul>
    </div>
  );
}

export function CheckBar({ check }: { check: LiveCheck }) {
  const { state, blocking, warnings } = check;
  if (state === 'ready')
    return (
      <div className={`${styles.group} ${styles.ready}`} role="status" aria-live="polite">
        <p className={styles.head}>
          <CircleCheck size={18} strokeWidth={2} aria-hidden="true" /> Ready to send: every check passes
        </p>
      </div>
    );
  return (
    <div className={styles.stack} role="status" aria-live="polite">
      <Group kind="block" flags={blocking} />
      <Group kind="warn" flags={warnings} />
    </div>
  );
}
