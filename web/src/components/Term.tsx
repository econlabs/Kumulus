/**
 * A German insurance term with its meaning from the handbook glossary (G2, P7): marked `lang="de"`, with a tooltip
 * on hover and on keyboard focus. Terms the glossary doesn't know render as plain German text.
 */
import { Tooltip } from 'radix-ui';
import type { ReactNode } from 'react';
import { useData } from '../data/context';
import styles from './Term.module.css';

export function Term({ term, children }: { term: string; children?: ReactNode }) {
  const { glossary } = useData();
  const entry = glossary.get(term);
  const text = children ?? term;
  if (!entry) return <span lang="de">{text}</span>;
  return (
    <Tooltip.Root>
      <Tooltip.Trigger asChild>
        <span lang="de" tabIndex={0} className={styles.term}>
          {text}
        </span>
      </Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content className={styles.tip} sideOffset={6} collisionPadding={16}>
          <span className={styles.word} lang="de">
            {term}
          </span>
          <span>{entry.meaning}</span>
          <span className={styles.source}>Source: {entry.source}</span>
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  );
}
