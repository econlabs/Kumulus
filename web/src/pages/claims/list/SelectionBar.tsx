/**
 * The bar under the list while rows are selected (I8): one approval for many ready replies instead of opening each.
 * Only ready rows can be selected (no block flag, nothing to fill in).
 */
import styles from './SelectionBar.module.css';

export function SelectionBar({ count, readOnly, onSend, onClear }: { count: number; readOnly: boolean; onSend(): void; onClear(): void }) {
  return (
    <div className={styles.bar} role="region" aria-label="Selection">
      <span className="tabular">
        <strong>{count}</strong> selected, every one ready
      </span>
      <button type="button" className={styles.clear} onClick={onClear}>
        Clear
      </button>
      <button type="button" className={styles.send} onClick={onSend} disabled={readOnly} title={readOnly ? 'Open in another tab' : undefined}>
        Send {count} {count === 1 ? 'reply' : 'replies'} (simulated)
      </button>
    </div>
  );
}
