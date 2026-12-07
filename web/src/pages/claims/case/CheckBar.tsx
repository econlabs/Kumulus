/**
 * The live check bar (14.4): Ready, Needs your input (n) or Blocked (n), with every reason and its rule.
 */
import { CircleCheck, OctagonAlert, TriangleAlert } from 'lucide-react';
import type { LiveCheck } from './useLiveCheck';
import { RuleBadge } from '../format';
import styles from './CheckBar.module.css';

export function CheckBar({ check }: { check: LiveCheck }) {
  const { state, blocking, warnings } = check;
  const Icon = state === 'ready' ? CircleCheck : state === 'blocked' ? OctagonAlert : TriangleAlert;
  const label = state === 'ready' ? 'Ready: every check passes' : state === 'blocked' ? `Blocked (${blocking.length})` : `Needs your input (${warnings.length})`;
  return (
    <div className={`${styles.bar} ${styles[state]}`} role="status" aria-live="polite">
      <p className={styles.head}>
        <Icon size={16} strokeWidth={2} aria-hidden="true" />
        {label}
      </p>
      {(blocking.length > 0 || warnings.length > 0) && (
        <ul className={styles.flags}>
          {[...blocking, ...warnings].map((f, i) => (
            <li key={`${f.id}-${i}`} className={f.severity === 'block' ? styles.block : styles.warn}>
              <RuleBadge rule={f.rule} /> {f.message}
              {f.evidence && <q className={styles.evidence}>{f.evidence}</q>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
