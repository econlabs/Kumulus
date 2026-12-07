/**
 * The grouped list (10.1, 10.2): one table, one section per group with its header (title, "x of n done", the
 * group's action). The "On hold" group is collapsed until opened. A click on a row opens its case.
 */
import { ChevronDown, ChevronRight } from 'lucide-react';
import { useLocation, useNavigate } from 'react-router';
import type { MouseEvent, ReactNode } from 'react';
import type { ClaimsList } from '../useClaimsList';
import { useClaimsPrefs } from '../../../state/claimsPrefs';
import { ON_HOLD_GROUP } from '../../../domain/grouping';
import type { Group } from '../../../domain/grouping';
import { ClaimRow } from './ClaimRow';
import styles from './ClaimTable.module.css';

interface ClaimTableProps {
  list: ClaimsList;
  openId: string | null;
  now: number;
  dueNowWindow: number;
  selection: ReadonlySet<string>;
  onSelect(ids: string[], selected: boolean): void;
  texts: ReadonlyMap<string, string>;
  /** The action shown in a group's header, if it has one. */
  groupAction(group: Group): ReactNode;
}

export function ClaimTable({ list, openId, now, dueNowWindow, selection, onSelect, texts, groupAction }: ClaimTableProps) {
  const navigate = useNavigate();
  const { search } = useLocation();
  const { group: tab, collapsed, toggleCollapsed } = useClaimsPrefs();

  /** A click anywhere on a row opens its case, except on its controls (the name is the link for the keyboard). */
  const onRowClick = (e: MouseEvent<HTMLDivElement>) => {
    const target = e.target as HTMLElement;
    if (target.closest('input, a, button, label')) return;
    const id = target.closest('[data-item]')?.getAttribute('data-item');
    if (id) navigate({ pathname: `/claims/${id}`, search });
  };
  const isCollapsed = (g: Group) => {
    const key = `${tab}:${g.id}`;
    // "On hold" starts collapsed; a click toggles it like any other group.
    return g.id === ON_HOLD_GROUP ? !collapsed.includes(key) : collapsed.includes(key);
  };

  if (list.groups.length === 0)
    return <p className={styles.empty}>No work item matches these filters. Clear a filter to see more.</p>;

  return (
    <div role="table" aria-label="Work items, grouped and sorted; select a row to open its case" className={styles.table} onClick={onRowClick}>
      <div role="rowgroup" className="visually-hidden">
        <div role="row">
          {['Select', 'Status', 'Due', 'Customer', 'Damage', 'Why here', 'Policy link', 'Reply', 'Channel'].map((h) => (
            <span role="columnheader" key={h}>
              {h}
            </span>
          ))}
        </div>
      </div>
      {list.groups.map((g) => {
        const rows = g.items.map((it) => list.rows.get(it.id)!);
        const done = rows.filter((r) => r.done).length;
        const ready = rows.filter((r) => r.status === 'ready').map((r) => r.it.id);
        const folded = isCollapsed(g);
        const allSelected = ready.length > 0 && ready.every((id) => selection.has(id));
        return (
          <div role="rowgroup" key={g.id} className={styles.group} aria-label={g.title}>
            <div role="row" className={styles.groupHeader}>
              <div role="columnheader" className={styles.groupBar}>
                  <input
                    type="checkbox"
                    checked={allSelected}
                    disabled={ready.length === 0}
                    onChange={(e) => onSelect(ready, e.target.checked)}
                    aria-label={`Select all ${ready.length} ready in ${g.title}`}
                    title={ready.length ? `Select all ${ready.length} ready` : 'No row in this group is ready'}
                  />
                  <button type="button" className={styles.groupToggle} onClick={() => toggleCollapsed(`${tab}:${g.id}`)} aria-expanded={!folded}>
                    {folded ? <ChevronRight size={14} aria-hidden="true" /> : <ChevronDown size={14} aria-hidden="true" />}
                    <span className={styles.groupTitle}>{g.title}</span>
                    <span className={`${styles.groupCount} tabular`}>{g.items.length}</span>
                  </button>
                  <span className={`${styles.groupDone} tabular`}>{done ? `${done} of ${g.items.length} done` : ''}</span>
                  <span className={styles.groupAction}>{groupAction(g)}</span>
              </div>
            </div>
            {!folded &&
              rows.map((row) => (
                <ClaimRow
                  key={row.it.id}
                  row={row}
                  now={now}
                  dueNowWindow={dueNowWindow}
                  selected={selection.has(row.it.id)}
                  selectable={row.status === 'ready'}
                  open={row.it.id === openId}
                  edited={texts.has(row.it.id)}
                  onSelect={(sel) => onSelect([row.it.id], sel)}
                  search={search}
                />
              ))}
          </div>
        );
      })}
    </div>
  );
}
