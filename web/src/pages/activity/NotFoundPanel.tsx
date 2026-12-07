/**
 * Actions whose case is not in this data (14.2, I18): after new data, an action finds its case by its claims; where
 * none of them exists any more, it is listed here, never dropped silently.
 */
import type { ActivityEntry } from '../../domain/workspace';
import { describe } from '../../copy/activity';
import { useData } from '../../data/context';
import { formatTime } from '../../domain/time';
import { Panel } from '../../components/Panel';
import styles from './SidePanels.module.css';

export function NotFoundPanel({ entries, labels }: { entries: ActivityEntry[]; labels: Record<string, string> }) {
  const { data } = useData();
  return (
    <Panel label="Not found" title={`Not found in the new data (${entries.length})`}>
      <p className={styles.note}>None of the claims of these cases is in the data loaded now. Your record keeps them.</p>
      <ul className={styles.notFound}>
        {entries.map((e) => (
          <li key={e.id}>
            <span className="tabular">{formatTime(e.at)}</span> {e.itemId} ({e.claimIds.join(', ') || 'no claims'}): {describe(e, data.rules.workspace, labels)}
          </li>
        ))}
      </ul>
    </Panel>
  );
}
