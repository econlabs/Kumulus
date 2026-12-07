/**
 * The case summary (11.1, 2): why the case is on Lena's list today, in the pipeline's words with their rule badges,
 * and the customer's open questions in their own words. The work-plan step is named in the subtitle only; the
 * heading says what the section is (Max, 7 Dec). What the handbook requires follows in RuleChecks.
 */
import type { WorkItem } from '../../../domain/types';
import type { Step } from '../../../domain/steps';
import { RuleBadge, rulesIn } from '../format';
import { WithTerms } from '../../../components/WithTerms';
import styles from './WhyHere.module.css';

export function WhyHere({ it, step }: { it: WorkItem; step: Step }) {
  return (
    <section className={styles.why} aria-labelledby="why-title">
      <div>
        <h3 id="why-title" className={styles.title}>
          Case summary
        </h3>
        <p className={styles.lead}>
          Why this case is on your list today. In the work plan: step {step.n}, {step.title}.
        </p>
      </div>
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
          <p className={styles.sub}>Open questions of the customer</p>
          <ul>
            {it.open_questions.map((q) => (
              <li key={`${q.id}-${q.at}`}>
                <strong>{q.label}</strong> <q>{q.evidence}</q>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
