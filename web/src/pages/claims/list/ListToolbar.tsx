/**
 * Above the list: the grouping tabs (10.1), the sort (10.3), "Show done" and the search (10.4). The search box takes
 * focus with "/".
 */
import { Search } from 'lucide-react';
import { forwardRef } from 'react';
import { GROUP_TABS } from '../../../domain/grouping';
import { SORTS } from '../../../domain/sorting';
import { useClaimsPrefs } from '../../../state/claimsPrefs';
import { FilterMenu } from './FilterMenu';
import styles from './ListToolbar.module.css';

interface ListToolbarProps {
  search: string;
  onSearch(value: string): void;
}

export const ListToolbar = forwardRef<HTMLInputElement, ListToolbarProps>(function ListToolbar({ search, onSearch }, searchRef) {
  const { group, sort, showDone, setGroup, setSort, setShowDone } = useClaimsPrefs();
  return (
    <div className={styles.toolbar}>
      <div role="tablist" aria-label="Group by" className={styles.tabs}>
        {GROUP_TABS.map((t) => (
          <button key={t.id} type="button" role="tab" aria-selected={group === t.id} className={styles.tab} onClick={() => setGroup(t.id)}>
            {t.title}
          </button>
        ))}
      </div>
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
