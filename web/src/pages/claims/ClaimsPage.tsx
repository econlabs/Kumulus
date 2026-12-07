/**
 * The Claims pane (SPEC 10-12): the list on the left (about 40 % next to an open case, all of the width without one)
 * and the case on the right, each with its own scroll. The URL carries the open case and the filters, so every case
 * and every filtered list can be linked.
 *
 * Keyboard (10.2): j / k next and previous case, x select the open case, / search, Esc close the case.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate, useParams, useSearchParams } from 'react-router';
import { useData } from '../../data/context';
import { useDb } from '../../db/context';
import { useClock } from '../../state/useClock';
import { applyingFlags, customerMessage } from '../../domain/caseState';
import type { Group } from '../../domain/grouping';
import { fromMin } from '../../domain/time';
import { useClaimsList } from './useClaimsList';
import { provenanceOf, useActions } from './useActions';
import { ListToolbar } from './list/ListToolbar';
import { FilterChips } from './list/FilterChips';
import { ClaimTable } from './list/ClaimTable';
import { SelectionBar } from './list/SelectionBar';
import { CaseView } from './case/CaseView';
import { Planned } from '../../components/Planned';
import styles from './ClaimsPage.module.css';

export function ClaimsPage() {
  const { '*': rest = '' } = useParams();
  const { search } = useLocation();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const { itemById } = useData();
  const { workspace, info } = useDb();
  const clock = useClock();
  const list = useClaimsList();
  const actions = useActions();
  const searchRef = useRef<HTMLInputElement>(null);
  const [selection, setSelection] = useState<ReadonlySet<string>>(new Set());

  const mode = rest === 'batch' || rest === 'answers' ? rest : null;
  const openId = !mode && rest ? rest : null;
  const openItem = openId ? itemById.get(openId) ?? null : null;

  /** Open a case, keeping the list's filters. */
  const open = useCallback((id: string | null) => navigate({ pathname: id ? `/claims/${id}` : '/claims', search }), [navigate, search]);

  /** After an action, the next case of the same group opens (I8). */
  const openNext = useCallback(
    (fromId: string) => {
      const i = list.order.indexOf(fromId);
      const next = list.order.slice(i + 1).find((id) => !list.rows.get(id)?.done) ?? null;
      open(next);
    },
    [list, open],
  );

  const select = useCallback((ids: string[], on: boolean) => {
    setSelection((prev) => {
      const next = new Set(prev);
      ids.forEach((id) => (on ? next.add(id) : next.delete(id)));
      return next;
    });
  }, []);

  /** Send the prepared replies of the selected rows (all of them ready) in one batch. */
  const sendSelected = useCallback(async () => {
    const items = [...selection].map((id) => list.rows.get(id)).filter((r) => r && r.status === 'ready' && !r.done);
    const replies = items.flatMap((r) => {
      const msg = customerMessage(r!.it);
      if (!msg?.check) return [];
      return [{ it: r!.it, text: msg.text, flags: applyingFlags(msg.check.flags, r!.it, workspace), provenance: provenanceOf(msg, msg.text), subject: msg.subject }];
    });
    if (replies.length) await actions.sendReplies(replies, `B-${fromMin(clock.now)}-${replies.length}`);
    setSelection(new Set());
  }, [selection, list.rows, workspace, actions, clock.now]);

  const checkSelected = useCallback(
    async (ids: string[]) => {
      await actions.checked(ids.map((id) => itemById.get(id)!).filter(Boolean));
      setSelection(new Set());
    },
    [actions, itemById],
  );

  /** The action in a group's header (10.1). */
  const groupAction = useCallback(
    (g: Group) => {
      if (g.id === 'questions')
        return (
          <a className={styles.groupLink} href="#/claims/answers">
            Answer once
          </a>
        );
      if (g.id === 'no_action') {
        const open = g.items.filter((it) => !list.rows.get(it.id)?.done).map((it) => it.id);
        return open.length && !info.readOnly ? (
          <button type="button" className={styles.groupButton} onClick={() => void checkSelected(open)}>
            Checked, nothing to do ({open.length})
          </button>
        ) : null;
      }
      return null;
    },
    [list.rows, checkSelected, info.readOnly],
  );

  // Keyboard shortcuts, except while typing.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (el.closest('input, textarea, select, [contenteditable="true"]') || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === '/') {
        e.preventDefault();
        searchRef.current?.focus();
      } else if (e.key === 'j' || e.key === 'k') {
        const i = openId ? list.order.indexOf(openId) : -1;
        const next = list.order[e.key === 'j' ? i + 1 : Math.max(i - 1, 0)];
        if (next) open(next);
      } else if (e.key === 'x' && openId && list.rows.get(openId)?.status === 'ready') {
        select([openId], !selection.has(openId));
      } else if (e.key === 'Escape' && openId) {
        open(null);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [openId, list, open, select, selection]);

  const setSearch = (q: string) => {
    const next = new URLSearchParams(params);
    if (q) next.set('q', q);
    else next.delete('q');
    setParams(next, { replace: true });
  };

  const right = useMemo(() => {
    if (mode === 'batch')
      return (
        <Planned title="Batch approval" milestone="M5">
          The 58 standard replies with samples to read and one approval for all of them. Until then, select the ready rows in step 4 and send them from the list.
        </Planned>
      );
    if (mode === 'answers')
      return (
        <Planned title="Answer once" milestone="M5">
          One approved answer per question type, filled into every reply that asks it.
        </Planned>
      );
    if (openItem) return <CaseView key={openItem.id} it={openItem} row={list.rows.get(openItem.id)!} actions={actions} onDone={() => openNext(openItem.id)} />;
    if (openId) return <p className={styles.placeholder}>There is no work item {openId} in this data. Choose one on the left.</p>;
    return null;
  }, [mode, openItem, openId, list.rows, actions, openNext]);

  return (
    <div className={`${styles.page} ${right ? styles.split : ''}`}>
      <h1 className="visually-hidden">Claims</h1>
      <section className={styles.list} aria-label="Work items">
        <ListToolbar ref={searchRef} search={list.filters.search} onSearch={setSearch} />
        <FilterChips filters={list.filters} shown={list.shown} total={list.total} now={clock.now} />
        <div className={styles.scroll}>
          <ClaimTable
            list={list}
            openId={openId}
            now={clock.now}
            dueNowWindow={clock.dueNowWindow}
            selection={selection}
            onSelect={select}
            texts={workspace.texts}
            groupAction={groupAction}
          />
        </div>
        {selection.size > 0 && (
          <SelectionBar count={selection.size} readOnly={info.readOnly} onSend={() => void sendSelected()} onClear={() => setSelection(new Set())} />
        )}
      </section>
      {/* Keyed by the case, so a new case starts at its top (what to do first, I8). */}
      {right && (
        <section key={openId ?? mode ?? 'none'} className={styles.case}>
          {right}
        </section>
      )}
    </div>
  );
}
