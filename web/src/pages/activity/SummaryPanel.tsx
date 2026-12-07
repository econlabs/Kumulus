/** The summary of the day (14.6): done today, closed, on hold with their dates, what went out, and the one number. */
import { Link } from 'react-router';
import type { WorkItem } from '../../domain/types';
import { formatDay, formatTime, type Minutes } from '../../domain/time';
import { Panel } from '../../components/Panel';
import type { DaySummary } from './useActivity';
import styles from './SidePanels.module.css';

export function SummaryPanel({ summary: s, holds }: { summary: DaySummary; holds: { it: WorkItem; until: Minutes; reason: string }[] }) {
  const pct = Math.round(s.hero.share * 100);
  return (
    <Panel label="Summary" title={`${s.doneToday} of ${s.total} work items done today`}>
      <dl className={styles.counts}>
        <div>
          <dt>Closed</dt>
          <dd className="tabular">{s.closed}</dd>
        </div>
        <div>
          <dt>On hold</dt>
          <dd className="tabular">{s.onHold}</dd>
        </div>
        <div>
          <dt>Replies to customers</dt>
          <dd className="tabular">{s.repliesToCustomers}</dd>
        </div>
        <div>
          <dt>Calls logged</dt>
          <dd className="tabular">{s.calls}</dd>
        </div>
        <div>
          <dt>Handovers</dt>
          <dd className="tabular">{s.handovers}</dd>
        </div>
        <div>
          <dt>Messages to others</dt>
          <dd className="tabular">{s.messagesToOthers}</dd>
        </div>
        <div>
          <dt>Answers approved once</dt>
          <dd className="tabular">{s.answers}</dd>
        </div>
      </dl>
      <p className={styles.hero}>
        <Link to="/how/one-number">The one number</Link>: {s.hero.inTime} of {s.hero.total} storm claims had a first reply by the
        rules and in time ({pct} %).
      </p>
      {holds.length > 0 && (
        <div className={styles.holds}>
          <h3>On hold</h3>
          <ul>
            {holds.map((h) => (
              <li key={h.it.id}>
                <Link to={`/claims/${h.it.id}`}>{h.it.customer.name}</Link> until {formatDay(h.until)}, {formatTime(h.until)}
                {h.reason && <span className={styles.reason}>: {h.reason}</span>}
              </li>
            ))}
          </ul>
        </div>
      )}
    </Panel>
  );
}
