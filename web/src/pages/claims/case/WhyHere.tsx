/**
 * Why the case is here and what the handbook requires (11.1, 2): the step and its reasons with their rule badges,
 * the customer's open questions in their own words, and the handbook check of this case (P15): what needs action or
 * is violated first, the rules that are fine folded into one line.
 */
import type { WorkItem } from '../../../domain/types';
import type { Step } from '../../../domain/steps';
import { RuleBadge, rulesIn } from '../format';
import { WithTerms } from '../../../components/WithTerms';
import styles from './WhyHere.module.css';

export function WhyHere({ it, step }: { it: WorkItem; step: Step }) {
  const pressing = it.rule_checks.filter((r) => r.status === 'violation' || r.status === 'action');
  const fine = it.rule_checks.filter((r) => r.status === 'ok').map((r) => r.rule);
  return (
    <section className={styles.why} aria-labelledby="why-title">
      <h3 id="why-title" className={styles.title}>
        Step {step.n}: {step.title}
      </h3>
      <ul className={styles.reasons}>
        {it.reasons.map((r) => (
          <li key={r}>
            <WithTerms text={r} />{' '}
            {rulesIn(r).map((rule) => (
              <RuleBadge key={rule} rule={rule} />
            ))}
          </li>
        ))}
      </ul>
      {it.open_questions.length > 0 && (
        <div className={styles.questions}>
          <p className={styles.sub}>Open questions</p>
          <ul>
            {it.open_questions.map((q) => (
              <li key={`${q.id}-${q.at}`}>
                <strong>{q.label}</strong> <q>{q.evidence}</q>
              </li>
            ))}
          </ul>
        </div>
      )}
      <div className={styles.handbook}>
        <p className={styles.sub}>Handbook check</p>
        <ul>
          {pressing.map((r) => (
            <li key={r.rule} className={r.status === 'violation' ? styles.violation : styles.action}>
              <RuleBadge rule={r.rule} /> <span className={styles.statusWord}>{r.status === 'violation' ? 'Violated' : 'To do'}</span>{' '}
              <WithTerms text={r.why} />
            </li>
          ))}
        </ul>
        {fine.length > 0 && <p className={styles.fine}>Fine: {fine.join(', ')}. The rest doesn&apos;t apply to this case.</p>}
      </div>
    </section>
  );
}
