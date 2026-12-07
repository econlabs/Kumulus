/**
 * A full-page state while the app loads, or when it can't: what is happening, what went wrong and what fixes it.
 * Errors say what went wrong and what to do; they don't apologise (17.7).
 */
import styles from './LoadScreen.module.css';

export function LoadScreen({ title, detail, fix }: { title: string; detail?: string; fix?: string }) {
  const failed = Boolean(detail);
  return (
    <main className={styles.screen} aria-busy={!failed}>
      <div className={styles.box} role={failed ? 'alert' : 'status'}>
        <p className={styles.mark}>Kumulus Claims Cockpit</p>
        <h1>{title}</h1>
        {detail && <p className={styles.detail}>{detail}</p>}
        {fix && <p className={styles.fix}>{fix}</p>}
      </div>
    </main>
  );
}
