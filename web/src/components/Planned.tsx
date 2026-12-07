/**
 * A pane that is planned but not built yet: what it will do (from SPEC.md), and what the link asked for, so every
 * click on the Overview already lands somewhere honest.
 */
import { useLocation } from 'react-router';
import styles from './Planned.module.css';

export function Planned({ title, milestone, children }: { title: string; milestone: string; children: string }) {
  const { pathname, search } = useLocation();
  const asked = new URLSearchParams(search);
  return (
    <section className={styles.planned}>
      <h1>{title}</h1>
      <p className={styles.what}>{children}</p>
      <p className={styles.when}>Built in milestone {milestone} (SPEC section 19).</p>
      {(asked.size > 0 || pathname.split('/').length > 2) && (
        <p className={styles.asked}>
          This link asks for <code>{pathname + search}</code>.
        </p>
      )}
    </section>
  );
}
