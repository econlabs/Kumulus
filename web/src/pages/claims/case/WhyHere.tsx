/**
 * Why the case is here (11.1, 2; I31): the pipeline's reasons with their rule badges and the customer's open questions
 * in their own words. Evidence, so it folds under the work; folded it names the step of the work plan.
 */
import type { WorkItem } from '../../../domain/types';
import type { Step } from '../../../domain/steps';
import { RuleBadge, rulesIn } from '../format';
import { WithTerms } from '../../../components/WithTerms';
import { Fold } from './Fold';
import styles from './WhyHere.module.css';

export function WhyHere({ it, step, defaultOpen = false }: { it: WorkItem; step: Step; defaultOpen?: boolean }) {
  const questions = it.open_questions.length;
  return (
    <Fold
      id="why"
      defaultOpen={defaultOpen}
      title="Why it's here"
      summary={`Step ${step.n}, ${step.title}${questions ? ` · ${questions} open question${questions > 1 ? 's' : ''}` : ''}`}
    >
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
    </Fold>
  );
}
