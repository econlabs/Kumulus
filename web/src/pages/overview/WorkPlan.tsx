/**
 * Work plan by step (SPEC 9.4, section 3): the steps in their order (the order carries meaning), each with its work
 * items and how many are done. A row opens Claims filtered to that step; step 4 opens batch approval (12.1). Below, the work status of the day as one
 * segmented bar (14.5, I4).
 */
import { Link } from 'react-router';
import { Panel } from '../../components/Panel';
import { SegmentedBar } from '../../components/SegmentedBar';
import type { Overview } from '../../state/useOverview';
import styles from './WorkPlan.module.css';

const STATUS = [
  { id: 'open', label: 'Open', color: 'var(--line)', textOnFill: 'dark' as const },
  { id: 'handled', label: 'Handled', color: 'var(--good)' },
  { id: 'handed_over', label: 'Handed over', color: 'var(--ink-2)' },
  { id: 'on_hold', label: 'On hold', color: 'var(--attention)', textOnFill: 'dark' as const },
  { id: 'closed', label: 'Closed', color: 'var(--ink)' },
] as const;

export function WorkPlan({ o }: { o: Overview }) {
  const max = Math.max(1, ...o.steps.map((s) => s.total));
  const { needYou, oneApproval, nothingToday } = o.split;
  return (
    <Panel label="Work plan" title={`${needYou} need you · ${oneApproval} in one approval · ${nothingToday} nothing to send today`}>
      <ol className={styles.steps}>
        {o.steps.map(({ step, total, done }) => (
          <li key={step.id}>
            <Link to={step.id === 'batch' ? '/claims/batch' : `/claims?step=${step.id}`} className={styles.row} title={step.why}>
              <span className={styles.n}>{step.n}</span>
              <span className={styles.name}>{step.title}</span>
              <span className={styles.track} aria-hidden="true">
                {done > 0 && <span className={`${styles.done} ${done === total ? styles.end : ''}`} style={{ width: `${(done / max) * 100}%` }} />}
                {total > done && <span className={`${styles.open} ${styles.end}`} style={{ width: `${((total - done) / max) * 100}%` }} />}
              </span>
              <span className={`${styles.count} tabular`}>{total}</span>
              <span className={`${styles.doneText} tabular`}>{done ? `${done} done` : ''}</span>
            </Link>
          </li>
        ))}
      </ol>
      <div className={styles.status}>
        <SegmentedBar
          label={`Work status of ${o.items.total} work items`}
          caption={`Work status today: ${o.doneToday === 0 ? 'nothing done yet' : `${o.doneToday} of ${o.items.total} done`}`}
          segments={STATUS.map((s) => ({ ...s, value: o.status[s.id], to: s.id === 'open' ? '/claims' : '/activity' }))}
        />
      </div>
    </Panel>
  );
}
