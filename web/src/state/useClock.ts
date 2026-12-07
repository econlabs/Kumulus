/**
 * Hooks for the simulated clock: the current Clock, its range and quick jumps.
 */
import { useMemo } from 'react';
import { useData } from '../data/context';
import { useDb } from '../db/context';
import type { Clock } from '../domain/time';
import { clockJumps, clockRange, makeClock, useClockStore } from './clock';

/** The simulated clock now (rerenders when Lena moves it). */
export function useClock(): Clock {
  const { data } = useData();
  const offset = useClockStore((s) => s.offset);
  return useMemo(() => makeClock(data, offset), [data, offset]);
}

/** The range the clock may move in, and the quick jumps (both from the data and Lena's last action). */
export function useClockRange() {
  const { data } = useData();
  const { workspace } = useDb();
  return useMemo(() => {
    const range = clockRange(data, workspace.lastActionAt);
    return { range, jumps: clockJumps(data, data.work_items, range) };
  }, [data, workspace.lastActionAt]);
}
