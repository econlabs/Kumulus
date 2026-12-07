/**
 * The Overview's numbers for the current clock and workspace, computed once and shared by the shell (tab count,
 * deadline bar) and the Overview pane.
 */
import { useMemo } from 'react';
import { useData } from '../data/context';
import { useDb } from '../db/context';
import { overviewModel, type OverviewModel } from '../domain/overview';
import { nextHardDeadline } from '../domain/alerts';
import { deadlinesMet } from '../domain/progress';
import { toMin } from '../domain/time';
import { useClock, useClockRange } from './useClock';
import { workdayStart } from './clock';

export interface Overview extends OverviewModel {
  nextHard: ReturnType<typeof nextHardDeadline>;
}

export function useOverview(): Overview {
  const { data, plan } = useData();
  const { workspace } = useDb();
  const clock = useClock();
  const { range } = useClockRange();
  return useMemo(() => {
    // The timeline starts at the full hour before the snapshot (or the start of work), so "now" is on it.
    const snapshot = toMin(data.meta.snapshot_at);
    const from = Math.floor(Math.min(snapshot, workdayStart(data, snapshot)) / 60) * 60;
    const model = overviewModel(data, plan, workspace, clock, from, range.max);
    const isMet = deadlinesMet(workspace, data.rules.workspace, clock);
    return { ...model, nextHard: nextHardDeadline(data.work_items, clock, isMet) };
  }, [data, plan, workspace, clock, range.max]);
}
