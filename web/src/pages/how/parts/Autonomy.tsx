/**
 * Part 7, what the AI may send alone (memo question 3, SPEC 2.3): the autonomy policy from rules.json, and the rules
 * the tool adds where the handbook is silent, each with its switch in config.yaml and its value in this run (I12).
 */
import { Link } from 'react-router';
import { useData } from '../../../data/context';
import styles from './parts.module.css';

/** The rules added where the handbook is silent (I13–I17, D-11, D-14), by their switch in config.yaml. */
const ADDED: { key: string; rule: string }[] = [
  { key: 'do_not_drive_first', rule: 'Every storm car that must not be driven is handled in step 2, whatever else is open (I13).' },
  { key: 'batch_min_link_confidence', rule: 'A policy link found by one identifier only waits for Lena before any reply goes out (D-11).' },
  { key: 'partial_glass_out_of_batch', rule: 'A broken mirror or light keeps the reply out of the batch until it is clear whether R5 applies (I16).' },
  { key: 'due_now_window_minutes', rule: 'Any deadline closer than this pulls its case into step 1, whatever its step (D-14).' },
  { key: 'stale_days_invoice_unpaid', rule: 'An invoice received but not paid and closed after this many days goes to follow-up (I17).' },
  { key: 'late_payout_waits_too_long', rule: 'A payout Lena promised that is late counts as a customer waiting too long: step 3, not follow-up (I32).' },
  { key: 'remind_customer_after_days', rule: "A customer silent this long after Lena's question gets a reminder (I17)." },
  { key: 'stale_days_waiting_on_third_party', rule: 'No news from Dekra, a workshop or Klarsicht for this long goes to follow-up (I17).' },
];

export function Autonomy() {
  const { data } = useData();
  const a = data.rules.autonomy as { note: string; auto_send_lanes: string[]; allowed_categories: string[]; never_auto: string[] };
  const T = data.rules.thresholds as unknown as Record<string, string | number | boolean>;
  const batch = data.summary.batch;
  return (
    <>
      <p className={styles.text}>{a.note}</p>
      <div className={styles.twoCols}>
        <div>
          <p className={styles.text}>
            <strong>May send alone</strong> (today: the {batch.count} replies of the batch, which Lena still approves):
          </p>
          <ul className={styles.list}>
            {a.allowed_categories.map((c) => (
              <li key={c}>{c.replaceAll('_', ' ')}s that pass every check</li>
            ))}
            <li>only from the batch, with a policy link confirmed by at least two identifiers</li>
          </ul>
        </div>
        <div>
          <p className={styles.text}>
            <strong>Never alone:</strong>
          </p>
          <ul className={styles.list}>
            {a.never_auto.map((n) => (
              <li key={n}>{n}</li>
            ))}
          </ul>
        </div>
      </div>
      <p className={styles.text}>
        <strong>Rules we added where the handbook is silent.</strong> Each has a switch in <code>config.yaml</code>; changing
        it and running the pipeline again changes the work plan.
      </p>
      <table className={styles.table}>
        <thead>
          <tr>
            <th>Rule</th>
            <th>Switch</th>
            <th>Value</th>
          </tr>
        </thead>
        <tbody>
          {ADDED.map((r) => (
            <tr key={r.key}>
              <td>{r.rule}</td>
              <td>
                <code>{r.key}</code>
              </td>
              <td>{String(T[r.key] ?? '–')}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className={styles.note}>
        Every number and switch, with its source, is in <Link to="/how/assumptions">Assumptions</Link>.
      </p>
    </>
  );
}
