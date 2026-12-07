/**
 * The numbered parts of How it works, one after the other (16.1). A part's route scrolls it to the top, so a link
 * from the Overview ("How this is counted") lands on the part it promises.
 */
import { useEffect } from 'react';
import { PARTS } from './contents';
import styles from './HowItWorksPage.module.css';

export function Story({ focus }: { focus: string | null }) {
  useEffect(() => {
    if (focus) document.getElementById(`how-${focus}`)?.scrollIntoView({ block: 'start' });
  }, [focus]);
  return (
    <article className={styles.story}>
      <header className={styles.intro}>
        <h1>How it works</h1>
        <p>
          Why the tool says what it says, and whether to trust it. Every number on this page comes from the run that built
          the app, so it is as fresh as the data.
        </p>
      </header>
      {PARTS.map((p) => (
        <section key={p.id} id={`how-${p.id}`} className={styles.part} aria-labelledby={`how-${p.id}-title`}>
          <h2 id={`how-${p.id}-title`}>
            <span className={styles.n}>{p.n}</span> {p.title}
          </h2>
          <p.Component />
        </section>
      ))}
    </article>
  );
}
