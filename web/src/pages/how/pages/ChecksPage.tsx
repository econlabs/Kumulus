/**
 * Plausibility checks (SPEC 16.3, P14): every run compares sources that describe the same fact. Per check, how often
 * the sources agree, where they differ in a harmless way (info) and where they contradict (conflict); open a check to
 * see each case with the two values and why.
 */
import { useMemo } from 'react';
import { Link } from 'react-router';
import { useData } from '../../../data/context';
import styles from './pages.module.css';

export function ChecksPage() {
  const { data } = useData();
  const rows = [...data.summary.consistency].sort((a, b) => a.check - b.check);
  // The entries of each check on the work items (only those that aren't plain agreement are kept on the items).
  const entries = useMemo(() => {
    const m = new Map<number, { itemId: string; customer: string; a: string | number | null; b: string | number | null; result: string; why: string }[]>();
    for (const it of data.work_items)
      for (const e of it.consistency) {
        const list = m.get(e.check) ?? [];
        list.push({ itemId: it.id, customer: it.customer.name, a: e.a, b: e.b, result: e.result, why: e.why });
        m.set(e.check, list);
      }
    return m;
  }, [data]);
  const conflicts = rows.reduce((n, r) => n + r.conflict, 0);
  return (
    <article className={styles.page}>
      <h1 className={styles.title}>Plausibility checks</h1>
      <p className={styles.lead}>
        Every run compares sources that describe the same fact. Where they contradict ({conflicts} times now), the case says
        "Sources contradict" and stays out of the batch; the customer's own latest words win over a form, and Lena decides.
      </p>
      <div className={styles.wrap}>
        <table className={styles.table}>
          <thead>
            <tr>
              <th className={styles.num}>#</th>
              <th>Check</th>
              <th>Sources</th>
              <th className={styles.num}>Agree</th>
              <th className={styles.num}>Info</th>
              <th className={styles.num}>Conflict</th>
              <th>Cases</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => {
              const list = entries.get(r.check) ?? [];
              return (
                <tr key={r.check}>
                  <td className={styles.num}>{r.check}</td>
                  <td>
                    <strong>{r.name}</strong>
                  </td>
                  <td>{r.sources}</td>
                  <td className={styles.num}>{r.ok}</td>
                  <td className={styles.num}>{r.info || ''}</td>
                  <td className={styles.num}>{r.conflict ? <span className={`${styles.chip} ${styles.critical}`}>{r.conflict}</span> : ''}</td>
                  <td>
                    {list.length > 0 ? (
                      <details>
                        <summary>
                          {list.length} {list.length === 1 ? 'case' : 'cases'}
                        </summary>
                        <ul style={{ margin: '4px 0 0', paddingLeft: '1.1em' }}>
                          {list.map((e, i) => (
                            <li key={`${e.itemId}-${i}`}>
                              <Link to={`/claims/${e.itemId}`}>{e.customer}</Link> <span className={styles.small}>({e.result})</span>: {e.why}
                            </li>
                          ))}
                        </ul>
                      </details>
                    ) : (
                      ''
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </article>
  );
}
