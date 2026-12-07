/**
 * Part 10, assumptions (SPEC 16.1): what the tool assumes where the case or the handbook is silent, and every number
 * and switch of config.yaml with its value in this run and where it comes from (I12).
 */
import { useData } from '../../../data/context';
import styles from './parts.module.css';

export function Assumptions() {
  const { data } = useData();
  const T = data.rules.thresholds as unknown as Record<string, string | number | boolean>;
  const cfg = data.meta.config;
  const keys = [...(cfg?.handbook ?? []).map((k) => ({ k, from: 'handbook' })), ...(cfg?.decisions ?? []).map((k) => ({ k, from: 'our decision' }))];
  return (
    <>
      <ul className={styles.list}>
        <li>
          <strong>R7 covers every unanswered customer message</strong>, not only new claims (I19): customers who answered Lena
          weeks ago are the clearest breach of service. This is our reading, not the handbook's words.
        </li>
        <li>
          <strong>A broken mirror or light</strong> keeps a reply out of the batch until it is clear whether R5 applies (I16).
        </li>
        <li>
          <strong>Amounts are net</strong> (the workshop's estimate and the assessor's figure, as the workshop confirms).
        </li>
        <li>
          <strong>Day 1 of a rental is the pick-up day</strong>; a working day is 24 hours that skip the weekend.
        </li>
        <li>
          <strong>Hail goes to Dekra</strong> unless an amount is known (R6); a glass invoice means the car may be driven again.
        </li>
        <li>
          <strong>The texts are English translations</strong> of German originals; German terms stay German and carry their
          meaning on hover.
        </li>
        <li>
          <strong>payout_pending means not paid yet.</strong> Documents are recognised by their file names only.
        </li>
        <li>
          <strong>{T.photos_complete_min} photos count as a complete set.</strong> The handbook has no photo rule; the number
          only changes the wording of the reply, never a step, a deadline or a block (Dekra assesses hail damage anyway, R6).
        </li>
      </ul>
      <table className={styles.table}>
        <caption className={styles.note} style={{ textAlign: 'left' }}>
          Every number and switch in config.yaml, as used in this run
        </caption>
        <thead>
          <tr>
            <th>Key</th>
            <th>Value</th>
            <th>From</th>
            <th>What it decides</th>
          </tr>
        </thead>
        <tbody>
          {keys.map(({ k, from }) => (
            <tr key={k}>
              <td>
                <code>{k}</code>
              </td>
              <td>{String(T[k])}</td>
              <td>{from}</td>
              <td>{cfg?.notes[k] ?? ''}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
