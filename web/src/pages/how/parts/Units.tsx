/**
 * Part 2, claims and work items (SPEC 16.1, I2): why every count in the app is in work items, with the event types and
 * the export statuses of the claims, which the Overview leaves out (I4, I7).
 */
import { useMemo } from 'react';
import { useData } from '../../../data/context';
import styles from './parts.module.css';

/** Counts of a field over the claims, most first. */
function countBy(values: string[]): [string, number][] {
  const m = new Map<string, number>();
  for (const v of values) m.set(v, (m.get(v) ?? 0) + 1);
  return [...m].sort((a, b) => b[1] - a[1]);
}

export function Units() {
  const { data } = useData();
  const q = data.summary.queue;
  const claims = Object.values(data.claims);
  const storm = data.work_items.filter((it) => it.storm).length;
  const events = useMemo(() => countBy(claims.map((c) => c.event_type)), [claims]);
  const statuses = useMemo(() => countBy(claims.map((c) => c.status)), [claims]);
  return (
    <>
      <p className={styles.text}>
        The export has <strong>{q.claims} claims</strong>. {q.duplicate_claims_merged} of them are a second report of the same
        damage: same policy, same event date (R4). Each is merged into the older claim, which leaves{' '}
        <strong>{q.work_items} work items</strong>, {storm} from the storm and {q.work_items - storm} older. The app counts work
        items everywhere: a duplicate is one piece of work and one reply, and "done" must use the same unit as the list.
      </p>
      <div className={styles.twoCols}>
        <table className={styles.table}>
          <caption className={styles.note} style={{ textAlign: 'left' }}>
            Claims by event type
          </caption>
          <thead>
            <tr>
              <th>Event type</th>
              <th className={styles.num}>Claims</th>
            </tr>
          </thead>
          <tbody>
            {events.map(([e, n]) => (
              <tr key={e}>
                <td>{e}</td>
                <td className={styles.num}>{n}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <table className={styles.table}>
          <caption className={styles.note} style={{ textAlign: 'left' }}>
            Claims by status in the export
          </caption>
          <thead>
            <tr>
              <th>Status</th>
              <th className={styles.num}>Claims</th>
            </tr>
          </thead>
          <tbody>
            {statuses.map(([st, n]) => (
              <tr key={st}>
                <td>{st.replaceAll('_', ' ')}</td>
                <td className={styles.num}>{n}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className={styles.note}>
        Neither table is on the Overview: one type and one status hold most claims, and neither says what to do today.
      </p>
    </>
  );
}
