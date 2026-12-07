/**
 * The fictional Kumulus wordmark: a cloud glyph (Kumul, the storm event) with hail in copper, the name in the serif,
 * and "Claims Cockpit" in the sans.
 */
import { Link } from 'react-router';
import styles from './Wordmark.module.css';

export function Wordmark() {
  return (
    <Link to="/" className={styles.mark}>
      <svg width="28" height="28" viewBox="0 0 32 32" aria-hidden="true">
        <path d="M9 21h14a5 5 0 0 0 .6-9.96A7 7 0 0 0 10.2 12 4.5 4.5 0 0 0 9 21z" fill="none" stroke="currentColor" strokeWidth="2" />
        <path d="M12 24l-1 3M17 24l-1 3M22 24l-1 3" stroke="var(--accent)" strokeWidth="2" />
      </svg>
      <span className={styles.name}>Kumulus</span>{' '}
      <span className={styles.product}>Claims Cockpit</span>
      <span className="visually-hidden">, Overview</span>
    </Link>
  );
}
