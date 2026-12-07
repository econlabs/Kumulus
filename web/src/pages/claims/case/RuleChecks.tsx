/**
 * The handbook rules of a case (11.1, 2; P15, I31): every rule of the handbook, checked by the pipeline for this case,
 * grouped by what it means for the case: to do (the rule asks Lena to act), fine (checked and in order) and doesn't
 * apply. The groups show the rule's own result for the case (case_status); a pending AI draft that breaks a rule is
 * named at the reply, where it would go out (Max, 7 Dec: a red "violated" above a reply that is ready was the draft's).
 * Evidence, so it folds under the work; folded it counts the groups.
 */
import { CircleCheck, TriangleAlert } from 'lucide-react';
import type { WorkItem } from '../../../domain/types';
import { RuleBadge } from '../format';
import { WithTerms } from '../../../components/WithTerms';
import { Fold } from './Fold';
import styles from './RuleChecks.module.css';

type Check = WorkItem['rule_checks'][number];

/** The rule's name without its id in front ("R7 Reply within one working day" -> "Reply within one working day"). */
const nameOf = (r: Check): string => (r.title.startsWith(`${r.rule} `) ? r.title.slice(r.rule.length + 1) : r.title);

export function RuleChecks({ it, defaultOpen = false }: { it: WorkItem; defaultOpen?: boolean }) {
  const by = (status: Check['case_status']) => it.rule_checks.filter((r) => r.case_status === status);
  const todo = by('action');
  const fine = by('ok');
  const none = by('not_applicable');
  const summary = [
    todo.length ? `${todo.length} to do` : null,
    fine.length ? `${fine.length} fine` : null,
    none.length ? `${none.length} don't apply` : null,
  ].filter(Boolean).join(' · ');
  return (
    <Fold id="rules" title="Handbook rules" summary={summary} defaultOpen={defaultOpen}>
      {todo.length > 0 && (
        <div className={`${styles.group} ${styles.todo}`}>
          <p className={styles.head}>
            <TriangleAlert size={18} aria-hidden="true" /> To do ({todo.length})
          </p>
          <ul>
            {todo.map((r) => (
              <li key={r.rule}>
                <RuleBadge rule={r.rule} /> <WithTerms text={r.case_why} />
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
              <li key={r.rule} title={r.case_why}>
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
    </Fold>
  );
}
