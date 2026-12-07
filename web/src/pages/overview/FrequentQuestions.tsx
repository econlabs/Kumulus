/**
 * Frequent questions (chart e, SPEC 9.4): which answer saves the most time. Ranked bars in one hue; a bar opens
 * answer-once mode for that question type. Types Lena has answered once get a check mark.
 */
import { Link } from 'react-router';
import { Check } from 'lucide-react';
import { useState } from 'react';
import { Panel } from '../../components/Panel';
import { TableToggle } from '../../components/TableToggle';
import type { QuestionCluster } from '../../domain/types';
import styles from './FrequentQuestions.module.css';

export function FrequentQuestions({ clusters, answered }: { clusters: QuestionCluster[]; answered: ReadonlySet<string> }) {
  const [asTable, setAsTable] = useState(false);
  const sorted = [...clusters].sort((a, b) => b.count - a.count || a.label.localeCompare(b.label));
  const max = Math.max(1, ...sorted.map((c) => c.count));
  const total = sorted.reduce((n, c) => n + c.count, 0);
  return (
    <Panel
      label="Frequent questions"
      title={`${total} questions of ${sorted.length} types, each answered once`}
      action={<TableToggle asTable={asTable} onToggle={() => setAsTable(!asTable)} />}
    >
      {asTable ? (
        <table className={`${styles.table} tabular`}>
          <thead>
            <tr>
              <th scope="col">Question</th>
              <th scope="col">Customers</th>
              <th scope="col">Answered</th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((c) => (
              <tr key={c.intent}>
                <th scope="row">{c.label}</th>
                <td>{c.count}</td>
                <td>{answered.has(c.intent) ? 'yes' : 'no'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <ol className={styles.bars}>
          {sorted.map((c) => (
            <li key={c.intent}>
              <Link to={`/claims/answers?intent=${c.intent}`} className={styles.row} title={c.hint ?? undefined}>
                <span className={styles.label}>
                  {answered.has(c.intent) && <Check size={14} strokeWidth={2} className={styles.check} aria-label="answered" />}
                  {c.label}
                </span>
                <span className={styles.track} aria-hidden="true">
                  <span className={styles.bar} style={{ width: `${(c.count / max) * 100}%` }} />
                </span>
                <span className={`${styles.count} tabular`}>{c.count}</span>
              </Link>
            </li>
          ))}
        </ol>
      )}
    </Panel>
  );
}
