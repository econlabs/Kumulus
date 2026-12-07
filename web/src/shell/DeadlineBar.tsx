/**
 * The deadline bar (D-13), directly under the top bar on every pane: how many work items are overdue and which hard
 * deadline comes next, with its countdown. It uses the dark announcement bar of the design reference (17.1), so the
 * most important line of the day sits where the design reserves space for announcements.
 */
import { Link } from 'react-router';
import { CircleAlert, CircleCheck } from 'lucide-react';
import { countdown, formatDue } from '../domain/time';
import { DEADLINE_NAMES, deadlineName } from '../copy/deadlines';
import type { DeadlineKind } from '../domain/types';
import { Term } from '../components/Term';
import styles from './DeadlineBar.module.css';

export interface DeadlineBarProps {
  overdue: number;
  next: { itemId: string; kind: string; due: number } | null;
  now: number;
}

export function DeadlineBar({ overdue, next, now }: DeadlineBarProps) {
  const term = next ? DEADLINE_NAMES[next.kind as DeadlineKind]?.term : undefined;
  return (
    <div className={styles.bar} role="region" aria-label="Deadlines">
      <p className={styles.overdue}>
        {overdue > 0 ? (
          <CircleAlert size={16} strokeWidth={1.75} className={styles.alert} aria-hidden="true" />
        ) : (
          <CircleCheck size={16} strokeWidth={1.75} aria-hidden="true" />
        )}
        <strong className="tabular">{overdue > 0 ? `${overdue} work items overdue` : 'No work item overdue'}</strong>
      </p>
      <p className={styles.next}>
        {next ? (
          <>
            Next hard deadline: {term ? <Term term={term}>{deadlineName(next.kind)}</Term> : deadlineName(next.kind)}{' '}
            <Link to={`/claims/${next.itemId}`} className={`${styles.link} tabular`} aria-label={`${formatDue(next.due, now)}: open the case`}>
              {formatDue(next.due, now)}
            </Link>
            , <span className="tabular">{countdown(next.due, now)}</span>
          </>
        ) : (
          'No hard deadline left'
        )}
      </p>
      <Link to="/claims?group=due" className={styles.show}>
        Show all deadlines
      </Link>
    </div>
  );
}
