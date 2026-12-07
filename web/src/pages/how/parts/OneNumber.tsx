/**
 * Part 9, the one number (SPEC 13, decision C3): what it counts, where it stands at the clock, why this number, and
 * how Kumulus would measure it in production.
 */
import { useOverview } from '../../../state/useOverview';
import { useData } from '../../../data/context';
import { formatTime } from '../../../domain/time';
import styles from './parts.module.css';

export function OneNumber() {
  const { data } = useData();
  const o = useOverview();
  const h = o.hero;
  const pct = (x: number) => `${Math.round(x * 1000) / 10} %`;
  return (
    <>
      <p className={styles.text}>
        <strong>The share of storm damage events whose first reply followed the rules and arrived in time.</strong> Now:{' '}
        {h.inTime} of {h.total} ({pct(h.share)}); {h.open} still open, {h.missed} missed{h.late ? `, ${h.late} answered late` : ''}.
        {h.nextDue !== null && ` The next falls due at ${formatTime(h.nextDue)}.`}
      </p>
      <ul className={styles.list}>
        <li>
          <strong>Storm damage events:</strong> the {h.total} work items from the storm with a first-reply deadline; a damage
          reported twice counts once.
        </li>
        <li>
          <strong>Followed the rules:</strong> a reply to the customer sent with no block flag and no open part for Lena, or a
          logged call (R7 says "reply", and a call is a reply). Internal messages and messages to anyone else don't count.
        </li>
        <li>
          <strong>In time:</strong> at or before the R7 due time, one working day after the report.
        </li>
      </ul>
      <p className={styles.text}>
        <strong>Why this number.</strong> It joins speed (R7) and correctness (R1–R7) in one figure and measures what the
        customer experiences. It can't be gamed: a fast but wrong reply can't be sent, and a correct but late one doesn't
        count.
      </p>
      <p className={styles.text}>
        <strong>In production:</strong> the same figure from the send log, per day of a storm, with a weekly audited sample of
        sent replies to confirm that "no block flag" really means "correct". Target: {data.rules.thresholds.one_number_target_pct} %.
        Shown only here, as a second figure: the share of AI drafts sent unchanged (Lena's baseline before the storm:{' '}
        {pct(data.summary.lena_baseline.unchanged_rate)}).
      </p>
    </>
  );
}
