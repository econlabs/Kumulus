/**
 * Above the list: the grouping tabs (10.1), the sort (10.3), "Show done" and the search (10.4). The search box takes
 * focus with "/". In batch approval and answer once (12) the task's title and the way back stand in for the tabs.
 */
import { Search } from 'lucide-react';
import { forwardRef } from 'react';
import { Link } from 'react-router';
import { GROUP_TABS } from '../../../domain/grouping';
import { SORTS } from '../../../domain/sorting';
import { useClaimsPrefs } from '../../../state/claimsPrefs';
import { FilterMenu } from './FilterMenu';
import styles from './ListToolbar.module.css';

interface ListToolbarProps {
  search: string;
  onSearch(value: string): void;
  /** In batch approval and answer once the list is grouped for the task: a title and the way back replace the tabs. */
  mode?: { title: string; detail: string } | null;
}

export const ListToolbar = forwardRef<HTMLInputElement, ListToolbarProps>(function ListToolbar({ search, onSearch, mode = null }, searchRef) {
  const { group, sort, showDone, setGroup, setSort, setShowDone } = useClaimsPrefs();
  return (
    <div className={styles.toolbar}>
      {mode ? (
        <div className={styles.mode}>
          <p>
            <strong>{mode.title}</strong> {mode.detail}
          </p>
          <Link to="/claims">Back to all cases</Link>
        </div>
      ) : (
        <div role="tablist" aria-label="Group by" className={styles.tabs}>
          {GROUP_TABS.map((t) => (
            <button key={t.id} type="button" role="tab" aria-selected={group === t.id} className={styles.tab} onClick={() => setGroup(t.id)}>
              {t.title}
            </button>
          ))}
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
        {!mode && group === 'due' ? (
          // Due is a list by deadline: within each group the earliest deadline comes first (I26).
          <span className={styles.sortNote} title="Within each group the earliest deadline comes first; the most overdue on top.">
            Sorted by due time
          </span>
        ) : (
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
        )}
        <label className={styles.check}>
          <input type="checkbox" checked={showDone} onChange={(e) => setShowDone(e.target.checked)} />
          Show done
        </label>
      </div>
    </div>
  );
});
