/**
 * The Claims list for the clock and Lena's work: every item with its step, status and next open deadline, filtered
 * by the URL's filters, grouped by the chosen tab and sorted (SPEC 10). Recomputed when anything it depends on moves.
 * In batch approval and answer once (12) the list shows the cases of the task, grouped for it.
 */
import { useMemo } from 'react';
import { useSearchParams } from 'react-router';
import { useData } from '../../data/context';
import { useDb } from '../../db/context';
import { useClock } from '../../state/useClock';
import { useClaimsPrefs } from '../../state/claimsPrefs';
import { useBatchExclusions } from '../../state/batchExclusions';
import { statusOutOfBatch } from '../../domain/batch';
import { stepOf, type StepId } from '../../domain/steps';
import { deadlinesMet, isDoneToday, nextOpenDue } from '../../domain/progress';
import type { RowStatus } from '../../domain/caseState';
import { currentReply, makeLiveCheck, replyFlags, replyStatus, type CurrentReply } from '../../domain/reply';
import { groupItems, inTab, type Group, type GroupBy } from '../../domain/grouping';
import { parseFilters, passes, type ClaimFilters } from '../../domain/filters';
import type { Flag, WorkItem } from '../../domain/types';
import type { ItemState } from '../../domain/workspace';

export interface RowInfo {
  it: WorkItem;
  step: StepId;
  done: boolean;
  status: RowStatus;
  nextDue: number | null;
  /** Lena's hold, while it lasts. */
  hold: ItemState | null;
  /** Taken out of the batch approval to be read on its own (shows as "Needs you"). */
  excluded: boolean;
  /** The reply as it stands now (prepared, with approved answers, or Lena's) and the flags that apply to it. */
  reply: CurrentReply;
  flags: Flag[];
}

/** What the list shows (12): every case, the replies of the batch approval, or the cases with an open question. */
export type ListMode = 'cases' | 'batch' | 'answers';

/** The grouping and the cases of the two modes; the cases mode uses Lena's tab and lists everything. */
const MODES: Record<Exclude<ListMode, 'cases'>, { group: GroupBy; keep(it: WorkItem): boolean }> = {
  batch: { group: 'plan', keep: (it) => it.lane === 'batch' },
  answers: { group: 'question', keep: (it) => it.open_questions.length > 0 },
};

export interface ClaimsList {
  groups: Group[];
  rows: ReadonlyMap<string, RowInfo>;
  /** Item ids in display order (for next/previous and j/k). */
  order: string[];
  filters: ClaimFilters;
  total: number;
  shown: number;
}

export function useClaimsList(mode: ListMode = 'cases'): ClaimsList {
  const { data, plan } = useData();
  const { workspace } = useDb();
  const clock = useClock();
  const [params] = useSearchParams();
  const { group: tab, sort, showDone } = useClaimsPrefs();
  const excluded = useBatchExclusions((s) => s.excluded);
  const filterKey = params.toString();

  return useMemo(() => {
    const filters = parseFilters(new URLSearchParams(filterKey));
    const isMet = deadlinesMet(workspace, data.rules.workspace, clock);
    const live = makeLiveCheck(data, clock.now);
    const rows = new Map<string, RowInfo>();
    for (const it of data.work_items) {
      const step = stepOf(it, clock, isMet);
      const done = isDoneToday(it, step, workspace, clock, isMet);
      const st = workspace.states.get(it.id);
      const hold = st && st.state === 'on_hold' && st.at <= clock.now && st.holdUntil !== null && st.holdUntil > clock.now ? st : null;
      const reply = currentReply(it, workspace);
      const flags = replyFlags(reply, it, workspace, live);
      const out = excluded.has(it.id);
      const status = done ? 'done' : statusOutOfBatch(replyStatus(it, reply, flags), out);
      rows.set(it.id, { it, step, done, status, nextDue: nextOpenDue(it, isMet), hold, excluded: out, reply, flags });
    }
    // The cases mode lists what Lena's tab holds (Questions: only items with an open question); the modes their own set.
    const group = mode === 'cases' ? tab : MODES[mode].group;
    const keep = mode === 'cases' ? (it: WorkItem) => inTab(it, tab) : MODES[mode].keep;
    const visible = data.work_items.filter((it) => {
      const r = rows.get(it.id)!;
      return keep(it) && (showDone || !r.done) && passes(it, r, filters, clock.now);
    });
    const labels = Object.fromEntries(data.summary.question_clusters.map((c) => [c.intent, c.label]));
    const groups = groupItems(visible, group, sort, clock, plan, {
      questionLabels: labels,
      isDone: (id) => rows.get(id)?.done ?? false,
      isMet,
      onHold: (it) => rows.get(it.id)?.hold !== null,
    });
    const order = [...new Set(groups.flatMap((g) => g.items.map((it) => it.id)))];
    return { groups, rows, order, filters, total: data.work_items.length, shown: visible.length };
  }, [data, plan, workspace, clock, filterKey, tab, sort, showDone, excluded, mode]);
}
