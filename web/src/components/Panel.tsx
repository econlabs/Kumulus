/**
 * A panel of the Overview: a white surface with a 1 px border, a section label (17.5) and a title that states the
 * finding (9.4). An optional action (for example "Show as table") sits on the right of the header.
 */
import type { ReactNode } from 'react';
import styles from './Panel.module.css';

interface PanelProps {
  label: string;
  title?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}

export function Panel({ label, title, action, children, className }: PanelProps) {
  return (
    <section className={`${styles.panel} ${className ?? ''}`} aria-label={label}>
      <header className={styles.header}>
        <div>
          <h2 className={styles.label}>{label}</h2>
          {title && <p className={styles.title}>{title}</p>}
        </div>
        {action}
      </header>
      {children}
    </section>
  );
}
