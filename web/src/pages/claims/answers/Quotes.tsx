/** What the customers wrote (12.2): every quote of the question type, with the case it comes from. */
import { Link } from 'react-router';
import type { QuestionCluster } from '../../../domain/types';
import { useData } from '../../../data/context';
import styles from './AnswerPanel.module.css';

export function Quotes({ cluster }: { cluster: QuestionCluster }) {
  const { itemById } = useData();
  return (
    <details className={styles.quotes}>
      <summary>What the customers wrote ({cluster.work_items.length})</summary>
      <ul>
        {cluster.work_items.map((w) => (
          <li key={`${w.work_item_id}-${w.evidence}`}>
            <q>{w.evidence}</q>{' '}
            <Link to={`/claims/${w.work_item_id}`} className={styles.who}>
              {itemById.get(w.work_item_id)?.customer.name ?? w.work_item_id}
            </Link>
          </li>
        ))}
      </ul>
    </details>
  );
}
