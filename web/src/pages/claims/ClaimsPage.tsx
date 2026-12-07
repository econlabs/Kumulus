/**
 * The Claims pane (SPEC 10-12): the list on the left (40 % next to an open case to start with, all of the width without
 * one) and the case on the right, each with its own scroll. Lena drags the line between them to give the list more or
 * less room (SplitHandle); the width is kept as a preference. The URL carries the open case and the filters, so every case
 * and every filtered list can be linked.
 *
 * Keyboard (10.2): j / k next and previous case, x select the open case, / search, Esc close the case.
 */
import { useCallback, useEffect, useMemo, useRef, useState, type CSSProperties } from 'react';
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router';
import { useData } from '../../data/context';
import { useDb } from '../../db/context';
import { useClock } from '../../state/useClock';
import { GROUP_TABS, type Group, type GroupBy } from '../../domain/grouping';
import { useClaimsPrefs } from '../../state/claimsPrefs';
import { clampShare } from '../../state/listSplit';
import { useBatchExclusions } from '../../state/batchExclusions';
import { batchSelectable, splitBatch } from '../../domain/batch';
import { useClaimsList, type RowInfo } from './useClaimsList';
import { batchId, replyToSend, useActions } from './useActions';
import { ListToolbar } from './list/ListToolbar';
import { FilterChips } from './list/FilterChips';
import { ClaimTable } from './list/ClaimTable';
import { SelectionBar } from './list/SelectionBar';
import { CaseView } from './case/CaseView';
import { AnswerPanel } from './answers/AnswerPanel';
import { BatchPanel } from './batch/BatchPanel';
import { SHARE_VAR, SplitHandle } from './SplitHandle';
import styles from './ClaimsPage.module.css';

export function ClaimsPage() {
  const { '*': rest = '' } = useParams();
  const { search } = useLocation();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const { data, itemById } = useData();
  const { info, workspace } = useDb();
  const clock = useClock();
  const actions = useActions();
  const searchRef = useRef<HTMLInputElement>(null);
  const [selection, setSelection] = useState<ReadonlySet<string>>(new Set());

  const mode = rest === 'batch' || rest === 'answers' ? rest : null;
  const openId = !mode && rest ? rest : null;
  const openItem = openId ? itemById.get(openId) ?? null : null;
  const list = useClaimsList(mode ?? 'cases');
  // Answer once: the question type in the URL, else the most frequent one.
  const clusters = data.summary.question_clusters;
  const cluster = mode === 'answers' ? (clusters.find((c) => c.intent === params.get('intent')) ?? clusters[0] ?? null) : null;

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

  /** Send the replies of the selected rows as they stand now (all of them ready) in one batch. */
  const sendSelected = useCallback(async () => {
    const ready = [...selection].map((id) => list.rows.get(id)).filter((r): r is RowInfo => Boolean(r && r.status === 'ready' && !r.done));
    const replies = ready.filter((r) => r.reply.text.trim()).map(replyToSend);
    if (replies.length) await actions.sendReplies(replies, batchId(clock.now, replies.length));
    setSelection(new Set());
  }, [selection, list.rows, actions, clock.now]);

  const checkSelected = useCallback(
    async (ids: string[]) => {
      await actions.checked(ids.map((id) => itemById.get(id)!).filter(Boolean));
      setSelection(new Set());
    },
    [actions, itemById],
  );

  /** The action in a group's header (10.1): approve the batch, answer a question type once, check off step 7. */
  const groupAction = useCallback(
    (g: Group) => {
      const intents = new Set(clusters.map((c) => c.intent));
      if (mode === 'answers' && intents.has(g.id))
        return g.id === cluster?.intent ? (
          <span className={styles.groupNote}>Answering{workspace.answers.has(g.id) ? ', approved' : ''}</span>
        ) : (
          <Link className={styles.groupLink} to={`/claims/answers?intent=${g.id}`}>
            {workspace.answers.has(g.id) ? 'Approved: change' : 'Answer'}
          </Link>
        );
      if (mode === null && intents.has(g.id))
        return (
          <Link className={styles.groupLink} to={`/claims/answers?intent=${g.id}`}>
            Answer once
          </Link>
        );
      if (g.id === 'batch' && mode !== 'batch')
        return (
          <Link className={styles.groupLink} to="/claims/batch">
            Approve the batch
          </Link>
        );
      if (g.id === 'questions')
        return (
          <Link className={styles.groupLink} to="/claims/answers">
            Answer once
          </Link>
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
    [list.rows, checkSelected, info.readOnly, clusters, mode, cluster, workspace.answers],
  );

  // A link may ask for a grouping (`?group=due` from the deadline bar and the Overview's tiles): switch the tab to
  // it and drop it from the URL, so the tab stays Lena's to change.
  const setGroup = useClaimsPrefs((st) => st.setGroup);
  const tab = useClaimsPrefs((st) => st.group);
  // How wide the list is next to an open case; clamped again here, in case an old preference is out of bounds.
  const listShare = clampShare(useClaimsPrefs((st) => st.listShare));
  const setListShare = useClaimsPrefs((st) => st.setListShare);
  useEffect(() => {
    const asked = params.get('group');
    if (!asked) return;
    if (GROUP_TABS.some((t) => t.id === asked)) setGroup(asked as GroupBy);
    const next = new URLSearchParams(params);
    next.delete('group');
    setParams(next, { replace: true });
  }, [params, setParams, setGroup]);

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

  // Batch approval: the replies in the batch now, and taking one out (12.1).
  const exclude = useBatchExclusions((st) => st.exclude);
  const inBatch = useMemo(() => new Set(splitBatch(list.rows.values()).included.map((r) => r.it.id)), [list.rows]);

  // In the two modes the list is grouped for the task; its title replaces the grouping tabs (12).
  const modeTitle =
    mode === 'answers'
      ? { title: 'Answer once.', detail: 'Cases with an open question, by question type.' }
      : mode === 'batch'
        ? { title: 'Batch approval.', detail: 'The standard replies; untick one to read it on its own.' }
        : null;

  const right = useMemo(() => {
    if (mode === 'batch') return <BatchPanel list={list} actions={actions} />;
    if (mode === 'answers')
      return cluster ? (
        <AnswerPanel key={cluster.intent} cluster={cluster} list={list} actions={actions} />
      ) : (
        <p className={styles.placeholder}>No customer asked a question the handbook leaves to you.</p>
      );
    if (openItem) return <CaseView key={openItem.id} it={openItem} row={list.rows.get(openItem.id)!} actions={actions} onDone={() => openNext(openItem.id)} />;
    if (openId) return <p className={styles.placeholder}>There is no work item {openId} in this data. Choose one on the left.</p>;
    return null;
  }, [mode, openItem, openId, list, actions, openNext, cluster]);

  return (
    <div
      className={`${styles.page} ${right ? styles.split : ''}`}
      style={right ? ({ [SHARE_VAR]: listShare } as CSSProperties) : undefined}
    >
      <h1 className="visually-hidden">Claims</h1>
      <section id="claims-list" className={styles.list} aria-label="Work items">
        <ListToolbar ref={searchRef} search={list.filters.search} onSearch={setSearch} mode={modeTitle} />
        <FilterChips filters={list.filters} shown={list.shown} total={list.total} now={clock.now} />
        <div className={styles.scroll}>
          <ClaimTable
            list={list}
            openId={openId}
            now={clock.now}
            dueNowWindow={clock.dueNowWindow}
            groupAction={groupAction}
            focusGroup={cluster?.intent ?? null}
            showStep={mode === 'answers' || (mode === null && tab !== 'plan')}
            {...(mode === 'batch'
              ? // In batch approval a ticked box means "in the batch"; unticking takes the reply out (12.1).
                { selection: inBatch, onSelect: (ids: string[], on: boolean) => exclude(ids, !on), canSelect: batchSelectable, selectNoun: 'in the batch' }
              : { selection, onSelect: select })}
          />
        </div>
        {mode !== 'batch' && selection.size > 0 && (
          <SelectionBar count={selection.size} readOnly={info.readOnly} onSend={() => void sendSelected()} onClear={() => setSelection(new Set())} />
        )}
      </section>
      {/* Keyed by the case, so a new case starts at its top (what to do first, I8). */}
      {right && <SplitHandle share={listShare} onChange={setListShare} controls="claims-list" />}
      {right && (
        <section key={openId ?? mode ?? 'none'} className={styles.case}>
          {right}
        </section>
      )}
    </div>
  );
}
