/**
 * Everything the Activity pane shows (SPEC 14.6), derived from Lena's record, the work plan and the clock: the log
 * newest first with the case each action belongs to and whether it can still be undone, the summary of the day,
 * the holds, the handover text and the actions whose case is gone after new data.
 */
import { useMemo } from 'react';
import { useSearchParams } from 'react-router';
import { useData } from '../../data/context';
import { useDb } from '../../db/context';
import { useClock } from '../../state/useClock';
import { useOverview } from '../../state/useOverview';
import { canUndo, parseActivityFilters, passesActivity, type ActivityFilters } from '../../domain/activity';
import { handoverText } from '../../domain/handover';
import { deadlinesMet, isDoneToday } from '../../domain/progress';
import { openRequiredActions } from '../../domain/caseButtons';
import { stepOf, type StepId } from '../../domain/steps';
import { endOfDay, toMin, type Minutes } from '../../domain/time';
import type { WorkItem } from '../../domain/types';
import type { ActivityEntry } from '../../domain/workspace';

export interface LogRow {
  e: ActivityEntry;
  /** The case in this data, or null (an approved answer, or a case that is gone). */
  it: WorkItem | null;
  undoable: boolean;
  /** For an undone action: the undo that undid it. */
  undoneBy: ActivityEntry | null;
}

export interface DaySummary {
  doneToday: number;
  total: number;
  closed: number;
  onHold: number;
  repliesToCustomers: number;
  calls: number;
  messagesToOthers: number;
  handovers: number;
  answers: number;
  hero: { inTime: number; total: number; share: number };
}

export interface Activity {
  /** The whole record, newest first, filtered. */
  rows: LogRow[];
  /** Actions recorded in all (undos included). */
  recorded: number;
  filters: ActivityFilters;
  summary: DaySummary;
  holds: { it: WorkItem; until: Minutes; reason: string }[];
  handover: string;
  /** Actions whose case isn't in this data any more (14.2). */
  notFound: ActivityEntry[];
  /** The step of a case now, for the step filter. */
  stepOf(caseId: string): StepId | null;
}

export function useActivity(): Activity {
  const { data, plan, itemById } = useData();
  const { workspace } = useDb();
  const clock = useClock();
  const overview = useOverview();
  const [params] = useSearchParams();
  const filterKey = params.toString();

  return useMemo(() => {
    const filters = parseActivityFilters(new URLSearchParams(filterKey));
    const isMet = deadlinesMet(workspace, data.rules.workspace, clock);
    const steps = new Map(data.work_items.map((it) => [it.id, stepOf(it, clock, isMet)]));
    const stepOfCase = (caseId: string) => steps.get(caseId) ?? null;
    const all = workspace.activity;
    const undoneBy = new Map(all.filter((x) => x.type === 'undo' && x.undoes !== null).map((x) => [x.undoes!, x]));

    const rows: LogRow[] = [...all]
      .reverse()
      .filter((e) => passesActivity(e, filters, stepOfCase, e.caseId))
      .map((e) => ({
        e,
        it: e.caseId ? (itemById.get(e.caseId) ?? null) : null,
        undoable: canUndo(e, all),
        undoneBy: undoneBy.get(e.id) ?? null,
      }));

    // The summary of the day at the clock (14.6): the same numbers the Overview shows, and what went out.
    const sent = workspace.messages.filter((m) => m.at <= clock.now);
    const summary: DaySummary = {
      doneToday: overview.doneToday,
      total: overview.items.total,
      closed: overview.closed,
      onHold: overview.status.on_hold,
      repliesToCustomers: sent.filter((m) => m.toParty === 'customer' && m.channel !== 'call').length,
      calls: sent.filter((m) => m.channel === 'call').length,
      messagesToOthers: sent.filter((m) => m.toParty !== 'customer').length,
      handovers: workspace.handovers.filter((h) => h.at <= clock.now).length,
      answers: workspace.answers.size,
      hero: { inTime: overview.hero.inTime, total: overview.hero.total, share: overview.hero.share },
    };

    const holds = [...workspace.states.values()]
      .filter((s) => s.state === 'on_hold' && s.holdUntil !== null && s.holdUntil > clock.now && s.at <= clock.now)
      .flatMap((s) => {
        const it = itemById.get(s.itemId);
        return it ? [{ it, until: s.holdUntil!, reason: s.reason ?? '' }] : [];
      })
      .sort((a, b) => a.until - b.until);

    // The handover (E4): open work per step, hard deadlines left today, holds, Lena's notes.
    const open = plan
      .map((step) => ({
        step,
        items: data.work_items.filter((it) => {
          if (steps.get(it.id) !== step.id) return false;
          const open = openRequiredActions(it, workspace, step.id, data.rules.workspace, data.rules.thresholds).length;
          return !isDoneToday(it, step.id, workspace, clock, isMet, open);
        }),
      }))
      .filter((g) => g.items.length > 0);
    const end = endOfDay(clock.now);
    const hardLeft = data.work_items
      .flatMap((it) =>
        it.deadlines
          .filter((d) => d.hard && toMin(d.due_at) < end && !isMet(it.id, d.kind))
          .map((d) => ({ due: toMin(d.due_at), title: d.title, it })),
      )
      .sort((a, b) => a.due - b.due);
    const handover = handoverText({
      handler: data.meta.handler,
      now: clock.now,
      total: summary.total,
      doneToday: summary.doneToday,
      closed: summary.closed,
      open,
      hardLeft,
      holds,
      record: all.filter((e) => !e.undone && e.type !== 'undo'),
      caseOf: (e) => (e.caseId ? (itemById.get(e.caseId) ?? null) : null),
    });

    const notFound = all.filter((e) => e.itemId !== null && e.caseId === null && e.type !== 'undo');
    return { rows, recorded: all.length, filters, summary, holds, handover, notFound, stepOf: stepOfCase };
  }, [data, plan, itemById, workspace, clock, overview, filterKey]);
}
