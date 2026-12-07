/** The table of contents of How it works: the numbered parts, then the pages of their own. Sticky on the left. */
import { Link } from 'react-router';
import { PAGES, PARTS } from './contents';
import styles from './HowItWorksPage.module.css';

export function Contents({ current }: { current: string | null }) {
  return (
    <nav className={styles.toc} aria-label="How it works, contents">
      <p className={styles.tocTitle}>How it works</p>
      <ol className={styles.parts}>
        {PARTS.map((p) => (
          <li key={p.id}>
            <Link to={`/how/${p.id}`} aria-current={current === p.id ? 'location' : undefined}>
              <span className={styles.n}>{p.n}</span>
              <span>{p.title}</span>
            </Link>
          </li>
        ))}
      </ol>
      <ul className={styles.pages}>
        {PAGES.map((p) => (
          <li key={p.id}>
            <Link to={`/how/${p.id}`} aria-current={current === p.id ? 'page' : undefined}>
              {p.title}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
