/**
 * "Show as table" for a chart (9.4, 17.8): every chart can be read as a table, so no value depends on hovering or
 * on colour.
 */
import { Table2, ChartColumn } from 'lucide-react';
import styles from './TableToggle.module.css';

export function TableToggle({ asTable, onToggle }: { asTable: boolean; onToggle(): void }) {
  const Icon = asTable ? ChartColumn : Table2;
  return (
    <button type="button" className={styles.toggle} aria-pressed={asTable} onClick={onToggle}>
      <Icon size={14} strokeWidth={1.75} aria-hidden="true" />
      {asTable ? 'Show as chart' : 'Show as table'}
    </button>
  );
}
