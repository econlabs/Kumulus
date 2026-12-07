/**
 * A card of the case whose content folds away (I31): the evidence (why the case is here, the handbook rules, the
 * history) sits under the work, one click away. The card's head names it and says in one line what it holds ("2 to do
 * · 1 fine · 6 don't apply"), so a folded card still answers its question. Which cards Lena keeps open is a UI
 * preference (claimsPrefs.folds): opened once, a card stays open on the next case.
 */
import type { ReactNode } from 'react';
import { ChevronDown, ChevronRight } from 'lucide-react';
import { useClaimsPrefs } from '../../../state/claimsPrefs';
import styles from './Fold.module.css';

interface FoldProps {
  /** The preference key and the base of the element ids ("why", "rules", "history"). */
  id: string;
  title: string;
  /** What the card holds, in one line, shown folded and open. */
  summary: ReactNode;
  children: ReactNode;
}

export function Fold({ id, title, summary, children }: FoldProps) {
  const open = useClaimsPrefs((s) => s.folds.includes(id));
  const toggle = useClaimsPrefs((s) => s.toggleFold);
  const Chevron = open ? ChevronDown : ChevronRight;
  return (
    <section className={styles.fold} aria-labelledby={`${id}-title`}>
      <h3 id={`${id}-title`} className={styles.heading}>
        <button type="button" className={styles.toggle} aria-expanded={open} aria-controls={`${id}-body`} onClick={() => toggle(id)}>
          <Chevron size={18} strokeWidth={1.75} aria-hidden="true" className={styles.chevron} />
          <span className={styles.title}>{title}</span>
          <span className={styles.summary}>{summary}</span>
        </button>
      </h3>
      {open && (
        <div id={`${id}-body`} className={styles.body}>
          {children}
        </div>
      )}
    </section>
  );
}
