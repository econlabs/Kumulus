/**
 * The four panes as tabs (I1): Overview, Claims, Activity, How it works. The Claims tab carries the number of work
 * items that need Lena and are not done yet.
 */
import { NavLink } from 'react-router';
import styles from './NavTabs.module.css';

export function NavTabs({ needYou }: { needYou: number }) {
  const cls = ({ isActive }: { isActive: boolean }) => `${styles.tab} ${isActive ? styles.active : ''}`;
  return (
    <nav aria-label="Panes" className={styles.tabs}>
      <NavLink to="/" end className={cls}>
        Overview
      </NavLink>
      <NavLink to="/claims" className={cls}>
        Claims <span className={`${styles.count} tabular`}>{needYou} need you</span>
      </NavLink>
      <NavLink to="/activity" className={cls}>
        Activity
      </NavLink>
      <NavLink to="/how" className={cls}>
        How it works
      </NavLink>
    </nav>
  );
}
