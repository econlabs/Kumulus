/**
 * The handbook rules of a case (11.1, 2; P15): every rule of the handbook, checked by the pipeline for this case,
 * grouped by what it means for Lena: violated (something breaks the rule), to do (the rule asks her to act), fine
 * (checked and in order) and doesn't apply. One heading per group instead of a status word on every line (Max, 7 Dec).
 */
import { CircleCheck, OctagonAlert, TriangleAlert } from 'lucide-react';
import type { WorkItem } from '../../../domain/types';
import { RuleBadge } from '../format';
import { WithTerms } from '../../../components/WithTerms';
import styles from './RuleChecks.module.css';

type Check = WorkItem['rule_checks'][number];

/** The rule's name without its id in front ("R7 Reply within one working day" -> "Reply within one working day"). */
const nameOf = (r: Check): string => (r.title.startsWith(`${r.rule} `) ? r.title.slice(r.rule.length + 1) : r.title);

export function RuleChecks({ it }: { it: WorkItem }) {
  const by = (status: Check['status']) => it.rule_checks.filter((r) => r.status === status);
  const violated = by('violation');
  const todo = by('action');
  const fine = by('ok');
  const none = by('not_applicable');
  return (
    <section className={styles.rules} aria-labelledby="rules-title">
      <div>
        <h3 id="rules-title" className={styles.title}>
          Handbook rules
        </h3>
        <p className={styles.lead}>Every rule of the handbook, checked for this case.</p>
      </div>

      {violated.length > 0 && (
        <div className={`${styles.group} ${styles.violated}`}>
          <p className={styles.head}>
            <OctagonAlert size={18} aria-hidden="true" /> Violated ({violated.length})
          </p>
          <ul>
            {violated.map((r) => (
              <li key={r.rule}>
                <RuleBadge rule={r.rule} /> <WithTerms text={r.why} />
              </li>
            ))}
          </ul>
        </div>
      )}

      {todo.length > 0 && (
        <div className={`${styles.group} ${styles.todo}`}>
          <p className={styles.head}>
            <TriangleAlert size={18} aria-hidden="true" /> To do ({todo.length})
          </p>
          <ul>
            {todo.map((r) => (
              <li key={r.rule}>
                <RuleBadge rule={r.rule} /> <WithTerms text={r.why} />
              </li>
            ))}
          </ul>
        </div>
      )}

      {fine.length > 0 && (
        <div className={`${styles.group} ${styles.fine}`}>
          <p className={styles.head}>
            <CircleCheck size={18} aria-hidden="true" /> Fine ({fine.length})
          </p>
          <ul>
            {fine.map((r) => (
              <li key={r.rule} title={r.why}>
                <RuleBadge rule={r.rule} /> <WithTerms text={nameOf(r)} />
              </li>
            ))}
          </ul>
        </div>
      )}

      {none.length > 0 && (
        <p className={styles.none}>
          Doesn&apos;t apply to this case ({none.length}): {none.map((r) => `${r.rule} ${nameOf(r)}`).join(' · ')}
        </p>
      )}
    </section>
  );
}
