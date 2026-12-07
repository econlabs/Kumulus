/**
 * The grouped list (10.1, 10.2): one table, one section per group with its header (title, "x of n done", the
 * group's action). The "On hold" group is collapsed until opened. A click on a row opens its case.
 */
import { ChevronDown, ChevronRight } from 'lucide-react';
import { useLocation, useNavigate } from 'react-router';
import { useEffect, useRef, type MouseEvent, type ReactNode } from 'react';
import type { ClaimsList, RowInfo } from '../useClaimsList';
import { useClaimsPrefs } from '../../../state/claimsPrefs';
import { useData } from '../../../data/context';
import { ON_HOLD_GROUP } from '../../../domain/grouping';
import { stepById } from '../../../domain/steps';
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
  /** The action shown in a group's header, if it has one. */
  groupAction(group: Group): ReactNode;
  /** Which rows can be ticked; by default the ready ones (in batch approval also those taken out of it). */
  canSelect?(row: RowInfo): boolean;
  /** What a ticked box means, for the group's box ("Select all 12 ready"). */
  selectNoun?: string;
  /** A group to scroll to the top of the list (the question type being answered, 12.2). */
  focusGroup?: string | null;
  /** Shows each row's work-plan step: on where the list isn't grouped by the work plan (answer once). */
  showStep?: boolean;
  /** Which list the collapsed groups belong to ("plan" or "question"), so each keeps its own. */
  collapseScope?: string;
}

const readyOnly = (row: RowInfo) => row.status === 'ready';

/**
 * The columns of a row (10.2) with the class that hides a header cell when the list is narrow (container query).
 * The policy link and the reply's origin are small marks (I30): the link only where the tool made it, the reply as
 * icons next to its channel, so "Why here" gets the room.
 */
const COLUMNS: [name: string, cls?: string][] = [
  ['Select', 'hSelect'], ['Status'], ['Due'], ['Customer'], ['Damage', 'hWide'], ['Why here', 'hWide'], ['Reply', 'hChannel'],
];

export function ClaimTable({
  list, openId, now, dueNowWindow, selection, onSelect, groupAction, canSelect = readyOnly, selectNoun = 'ready', focusGroup = null,
  showStep = false, collapseScope = 'plan',
}: ClaimTableProps) {
  const { plan } = useData();
  const navigate = useNavigate();
  const tableRef = useRef<HTMLDivElement>(null);
  // Bring the group in focus to the top of the list when it changes (not on every recount).
  useEffect(() => {
    if (!focusGroup) return;
    tableRef.current?.querySelector(`[data-group="${CSS.escape(focusGroup)}"]`)?.scrollIntoView({ block: 'start' });
  }, [focusGroup]);
  const { search } = useLocation();
  const { collapsed, toggleCollapsed } = useClaimsPrefs();

  /** A click anywhere on a row opens its case, except on its controls (the name is the link for the keyboard). */
  const onRowClick = (e: MouseEvent<HTMLDivElement>) => {
    const target = e.target as HTMLElement;
    if (target.closest('input, a, button, label')) return;
    const id = target.closest('[data-item]')?.getAttribute('data-item');
    if (id) navigate({ pathname: `/claims/${id}`, search });
  };
  const isCollapsed = (g: Group) => {
    const key = `${collapseScope}:${g.id}`;
    // "On hold" starts collapsed; a click toggles it like any other group.
    return g.id === ON_HOLD_GROUP ? !collapsed.includes(key) : collapsed.includes(key);
  };

  if (list.groups.length === 0)
    return <p className={styles.empty}>No work item matches these filters. Clear a filter to see more.</p>;

  return (
    <div ref={tableRef} role="table" aria-label="Work items, grouped and sorted; select a row to open its case" className={styles.table} onClick={onRowClick}>
      {/* The column names, once, above the groups; they stay in view while the list scrolls (sticky). */}
      <div role="rowgroup" className={styles.head}>
        <div role="row" className={styles.headRow}>
          {COLUMNS.map(([name, cls]) => (
            <span role="columnheader" key={name} className={cls ? styles[cls] : undefined}>
              {name === 'Select' ? <span className="visually-hidden">Select</span> : name}
            </span>
          ))}
        </div>
      </div>
      {list.groups.map((g) => {
        const rows = g.items.map((it) => list.rows.get(it.id)!);
        const done = rows.filter((r) => r.done).length;
        const ready = rows.filter(canSelect).map((r) => r.it.id);
        const folded = isCollapsed(g);
        const allSelected = ready.length > 0 && ready.every((id) => selection.has(id));
        return (
          <div role="rowgroup" key={g.id} className={styles.group} aria-label={g.title} data-group={g.id}>
            <div role="row" className={styles.groupHeader}>
              <div role="columnheader" className={styles.groupBar}>
                  <input
                    type="checkbox"
                    checked={allSelected}
                    disabled={ready.length === 0}
                    onChange={(e) => onSelect(ready, e.target.checked)}
                    aria-label={`Select all ${ready.length} ${selectNoun} in ${g.title}`}
                    title={ready.length ? `Select all ${ready.length} ${selectNoun}` : `No row in this group is ${selectNoun}`}
                  />
                  <button type="button" className={styles.groupToggle} onClick={() => toggleCollapsed(`${collapseScope}:${g.id}`)} aria-expanded={!folded}>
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
                  selectable={canSelect(row)}
                  open={row.it.id === openId}
                  onSelect={(sel) => onSelect([row.it.id], sel)}
                  search={search}
                  step={showStep ? stepById(plan, row.step) : undefined}
                />
              ))}
          </div>
        );
      })}
    </div>
  );
}
