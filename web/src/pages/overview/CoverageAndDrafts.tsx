/**
 * Two small panels: the storm's cover split (I4: a tall segmented bar; Haftpflicht opens step 5c, "Not covered"),
 * and the pending AI drafts (none can be sent as written, with the three most common reasons).
 */
import { Link } from 'react-router';
import { Panel } from '../../components/Panel';
import { SegmentedBar } from '../../components/SegmentedBar';
import { Term } from '../../components/Term';
import type { Overview } from '../../state/useOverview';
import type { KumulusData } from '../../domain/types';
import { flagName } from '../../copy/flags';
import styles from './CoverageAndDrafts.module.css';

const COVER_COLORS: Record<string, { color: string; textOnFill?: 'light' | 'dark'; to?: string }> = {
  Teilkasko: { color: 'var(--ink-2)' },
  Vollkasko: { color: 'var(--ink-3)' },
  Haftpflicht: { color: 'var(--attention)', textOnFill: 'dark', to: '/claims?step=not_covered' },
};

export function Coverage({ o }: { o: Overview }) {
  const notCovered = o.coverage.find((c) => c.cover === 'Haftpflicht')?.count ?? 0;
  return (
    <Panel
      label="Storm coverage"
      title={
        <>
          {notCovered} storm customers have <Term term="Haftpflicht" /> only: hail on their own car is not covered
        </>
      }
    >
      <SegmentedBar
        label="Cover of the storm damage events"
        segments={o.coverage.map((c) => ({ id: c.cover, label: c.cover, value: c.count, ...COVER_COLORS[c.cover]! }))}
      />
    </Panel>
  );
}

export function AiDrafts({ data }: { data: KumulusData }) {
  const pd = data.summary.pending_drafts;
  const replies = data.summary.suggested_customer_replies;
  const sendable = pd.verdicts.ok ?? 0;
  const reasons = Object.entries(pd.flag_counts)
    .sort(([, a], [, b]) => b - a)
    .slice(0, 3);
  return (
    <Panel label="AI drafts" title={`${pd.total} waiting, ${sendable} sendable as written`}>
      <ul className={styles.reasons}>
        {reasons.map(([id, n]) => (
          <li key={id}>
            <span className="tabular">{n}</span>
            {flagName(id, data.rules.checks)}
          </li>
        ))}
      </ul>
      <p className={styles.note}>
        Instead: {replies.total} suggested replies, checked; {replies.auto_send_eligible} ready for the batch.{' '}
        <Link to="/how/evidence">Why the AI drafts are blocked</Link>
      </p>
    </Panel>
  );
}
