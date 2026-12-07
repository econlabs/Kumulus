/**
 * A card of the case whose content folds away (I31): the evidence (why the case is here, the handbook rules, the
 * history) sits under the work, one click away. The card's head names it and says in one line what it holds ("2 to do
 * · 1 fine · 6 don't apply"), so a folded card still answers its question. A card Lena opened or closed stays so on the
 * next case (claimsPrefs.folds); one she never touched follows the layout (`defaultOpen`): open next to the work in a
 * wide case view, folded under it in a narrow one.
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
  /** Whether the card is open while Lena hasn't opened or closed it herself. */
  defaultOpen?: boolean;
  children: ReactNode;
}

export function Fold({ id, title, summary, defaultOpen = false, children }: FoldProps) {
  const open = useClaimsPrefs((s) => s.folds[id] ?? defaultOpen);
  const setFold = useClaimsPrefs((s) => s.setFold);
  const Chevron = open ? ChevronDown : ChevronRight;
  return (
    <section className={styles.fold} aria-labelledby={`${id}-title`}>
      <h3 id={`${id}-title`} className={styles.heading}>
        <button type="button" className={styles.toggle} aria-expanded={open} aria-controls={`${id}-body`} onClick={() => setFold(id, !open)}>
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
