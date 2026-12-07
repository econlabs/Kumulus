/**
 * The one number (SPEC 13): storm customers with a rule-compliant first reply in time. The only hero figure on the
 * screen, with a meter in three parts (in time, open, missed) and the next due time.
 */
import { Link } from 'react-router';
import type { HeroMetric } from '../../domain/metric';
import { formatDue } from '../../domain/time';
import { SegmentedBar } from '../../components/SegmentedBar';
import styles from './HeroLine.module.css';

export function HeroLine({ hero, now }: { hero: HeroMetric; now: number }) {
  const missed = hero.missed + hero.late;
  return (
    <section className={styles.hero} aria-labelledby="hero-label">
      <p className={styles.number}>
        {hero.inTime}
        <span className={styles.of}>of {hero.total}</span>
      </p>
      <div className={styles.words}>
        <p id="hero-label" className={styles.label}>
          Storm customers with a rule-compliant first reply in time
        </p>
        <SegmentedBar
          variant="thin"
          label="First replies to storm customers"
          segments={[
            { id: 'in_time', label: 'In time', value: hero.inTime, color: 'var(--good)' },
            { id: 'open', label: 'Open', value: hero.open, color: 'var(--line)' },
            { id: 'missed', label: 'Missed or late', value: missed, color: 'var(--critical)' },
          ]}
        />
        <p className={styles.sub}>
          {hero.nextDue !== null ? (
            <>
              Next due <span className="tabular">{formatDue(hero.nextDue, now)}</span>. {hero.dueToday} due by midnight.
            </>
          ) : (
            'No first reply open.'
          )}{' '}
          {missed > 0 && <span className={styles.missed}>{missed} missed.</span>}{' '}
          <Link to="/how/one-number">How this is counted</Link>
        </p>
      </div>
    </section>
  );
}
