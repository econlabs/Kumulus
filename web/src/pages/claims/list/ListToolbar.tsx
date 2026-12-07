/**
 * Above the list: the search (10.4), the filters, the sort (10.3) and "Show done". The search box takes focus with
 * "/". One list, the work plan (I30), so there are no tabs; in batch approval and answer once (12) the task's title
 * and the way back stand above the row.
 */
import { Search } from 'lucide-react';
import { forwardRef } from 'react';
import { Link } from 'react-router';
import { SORTS } from '../../../domain/sorting';
import { useClaimsPrefs } from '../../../state/claimsPrefs';
import { FilterMenu } from './FilterMenu';
import styles from './ListToolbar.module.css';

interface ListToolbarProps {
  search: string;
  onSearch(value: string): void;
  /** In batch approval and answer once the list is grouped for the task: its title and the way back. */
  mode?: { title: string; detail: string } | null;
}

export const ListToolbar = forwardRef<HTMLInputElement, ListToolbarProps>(function ListToolbar({ search, onSearch, mode = null }, searchRef) {
  const { sort, showDone, setSort, setShowDone } = useClaimsPrefs();
  return (
    <div className={styles.toolbar}>
      {mode && (
        <div className={styles.mode}>
          <p>
            <strong>{mode.title}</strong> {mode.detail}
          </p>
          <Link to="/claims">Back to all cases</Link>
        </div>
      )}
      <div className={styles.row}>
        <label className={styles.search}>
          <Search size={15} strokeWidth={1.75} aria-hidden="true" />
          <input
            ref={searchRef}
            type="search"
            value={search}
            onChange={(e) => onSearch(e.target.value)}
            placeholder="Name, plate, claim, policy, e-mail, phone"
            aria-label="Search claims (press / to focus)"
          />
          <kbd aria-hidden="true">/</kbd>
        </label>
        <FilterMenu />
        <label className={styles.sort}>
          Sort
          <select value={sort} onChange={(e) => setSort(e.target.value as typeof sort)} title={SORTS.find((s) => s.id === sort)?.explain}>
            {SORTS.map((s) => (
              <option key={s.id} value={s.id} title={s.explain}>
                {s.title}
              </option>
            ))}
          </select>
        </label>
        <label className={styles.check}>
          <input type="checkbox" checked={showDone} onChange={(e) => setShowDone(e.target.checked)} />
          Show done
        </label>
      </div>
    </div>
  );
});
