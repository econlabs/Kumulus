/**
 * A one-line notice under the deadline bar (storage, another tab, other data). It says what is going on and what to
 * do, with the status colour, an icon and words (never colour alone, 17.3).
 */
import { CircleAlert, Info } from 'lucide-react';
import type { ReactNode } from 'react';
import styles from './Banner.module.css';

export function Banner({ tone = 'attention', children }: { tone?: 'attention' | 'neutral'; children: ReactNode }) {
  const Icon = tone === 'attention' ? CircleAlert : Info;
  return (
    <div className={`${styles.banner} ${styles[tone]}`} role="status">
      <Icon size={16} strokeWidth={1.75} aria-hidden="true" />
      <span>{children}</span>
    </div>
  );
}
