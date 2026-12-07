/**
 * The KPI strip (SPEC 9.3): work items, done today, overdue, due within 24 hours, and the hard deadlines of the day.
 * Each tile is a link to where Lena acts on it (I7). No delta arrows: there is no previous period.
 */
import { Link } from 'react-router';
import type { ReactNode } from 'react';
import type { Overview } from '../../state/useOverview';
import { countdown, formatDuration, formatDueShort, formatTime } from '../../domain/time';
import { DEADLINE_NAMES, deadlineName } from '../../copy/deadlines';
import type { DeadlineKind } from '../../domain/types';
import { Term } from '../../components/Term';
import styles from './KpiStrip.module.css';

function Tile({ label, value, sub, to }: { label: string; value: ReactNode; sub?: ReactNode; to: string }) {
  return (
    <Link to={to} className={styles.tile}>
      <span className={styles.label}>{label}</span>
      <span className={styles.value}>{value}</span>
      {sub && <span className={styles.sub}>{sub}</span>}
    </Link>
  );
}

export function KpiStrip({ o, now }: { o: Overview; now: number }) {
  const share = o.items.total ? Math.round((o.doneToday / o.items.total) * 100) : 0;
  return (
    <div className={styles.strip}>
      <Tile label="Work items" value={o.items.total} sub={`${o.items.storm} storm · ${o.items.older} older`} to="/how/units" />
      <Tile
        label="Done today"
        value={
          <>
            {o.doneToday} <span className={styles.of}>of {o.items.total}</span>
          </>
        }
        sub={`${share}% · ${o.closed} closed`}
        to="/activity"
      />
      <Tile label="Overdue" value={o.overdue} sub="deadline passed" to="/claims?due=overdue" />
      <Tile label="Due within 24 h" value={o.dueWithin24h} sub={`by ${formatDueShort(now + 1440, now)}`} to="/claims?due=next_24h" />
      <div className={styles.tile}>
        <span className={styles.label}>
          Hard deadlines today <strong className={styles.hardCount}>{o.hardToday.length}</strong>
        </span>
        <ul className={styles.hard}>
          {o.hardToday.map((h) => {
            const term = DEADLINE_NAMES[h.kind as DeadlineKind]?.term;
            const name = deadlineName(h.kind);
            return (
              <li key={`${h.itemId}-${h.kind}`} className={styles[h.state]}>
                <span>
                  <Link to={`/claims/${h.itemId}`} className="tabular" aria-label={`${formatTime(h.due)} ${name}: open the case`}>
                    {formatTime(h.due)}
                  </Link>{' '}
                  {term ? <Term term={term}>{name}</Term> : name}
                </span>
                <span className={styles.countdown}>
                  {h.state === 'met' ? 'met' : h.due < now ? `${formatDuration(now - h.due)} late` : countdown(h.due, now)}
                </span>
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}
