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
import { groupItems, type Group, type GroupBy } from '../../domain/grouping';
import { parseFilters, passes, type ClaimFilters } from '../../domain/filters';
import type { Flag, WorkItem } from '../../domain/types';
import type { ItemState } from '../../domain/workspace';
import { openRequiredActions, promiseKept, type RequiredAction } from '../../domain/caseButtons';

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
  /** The required steps still open, in their order; the reply waits for them. */
  openRequired: RequiredAction[];
}

/** What the list shows (12): every case, the replies of the batch approval, or the cases with an open question. */
export type ListMode = 'cases' | 'batch' | 'answers';

/** The grouping and the cases of the two modes; the cases mode is the work plan with every case (I30). */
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
  const { sort, showDone } = useClaimsPrefs();
  const excluded = useBatchExclusions((s) => s.excluded);
  const filterKey = params.toString();

  return useMemo(() => {
    const filters = parseFilters(new URLSearchParams(filterKey));
    const isMet = deadlinesMet(workspace, data.rules.workspace, clock);
    const live = makeLiveCheck(data, clock.now);
    const rows = new Map<string, RowInfo>();
    for (const it of data.work_items) {
      const step = stepOf(it, clock, isMet);
      const open = openRequiredActions(it, workspace, step, data.rules.workspace, data.rules.thresholds);
      const done = isDoneToday(it, step, workspace, clock, isMet, open.length);
      const st = workspace.states.get(it.id);
      const hold = st && st.state === 'on_hold' && st.at <= clock.now && st.holdUntil !== null && st.holdUntil > clock.now ? st : null;
      const reply = currentReply(it, workspace);
      const flags = replyFlags(reply, it, workspace, live);
      const out = excluded.has(it.id);
      // A step Lena has to take herself comes before the reply, so the case isn't ready; a standard Dekra request
      // isn't such a step: a batch or a selection sends it first, then the reply.
      const replyState = statusOutOfBatch(replyStatus(it, reply, flags, (p) => promiseKept(p, it, workspace)), out);
      const status: RowStatus = done ? 'done' : replyState === 'ready' && open.some((a) => !a.bulk) ? 'needs_you' : replyState;
      rows.set(it.id, { it, step, done, status, nextDue: nextOpenDue(it, isMet), hold, excluded: out, reply, flags, openRequired: open });
    }
    // The cases mode lists every case by the work plan; the two modes their own set and grouping.
    const group: GroupBy = mode === 'cases' ? 'plan' : MODES[mode].group;
    const keep = mode === 'cases' ? () => true : MODES[mode].keep;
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
  }, [data, plan, workspace, clock, filterKey, sort, showDone, excluded, mode]);
}
