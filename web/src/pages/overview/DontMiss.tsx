/**
 * Don't miss (SPEC 9.4): where a mistake can hurt someone or escalate. A number is the chart here; each tile opens
 * Claims filtered to that tag.
 */
import { Link } from 'react-router';
import { Panel } from '../../components/Panel';
import type { Overview } from '../../state/useOverview';
import styles from './DontMiss.module.css';

export function DontMiss({ o }: { o: Overview }) {
  return (
    <Panel label="Don't miss" title="Where a mistake can hurt someone or escalate">
      <ul className={styles.tiles}>
        {o.dontMiss.map((t) => (
          <li key={t.id}>
            <Link to={`/claims?tag=${t.filter}`} className={styles.tile}>
              <span className={`${styles.count} tabular`}>{t.count}</span>
              <span className={styles.label}>
                {t.label}
                {t.note && <span className={styles.note}>{t.note}</span>}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </Panel>
  );
}
