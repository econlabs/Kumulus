/**
 * Keeps the clock's offset in workspace.db (app_session `clock_offset_min`), so a reload or a downloaded workspace
 * shows the same simulated time. Restores it each time a workspace is opened (start, load, reset); writes it shortly
 * after Lena moves the clock.
 */
import { useEffect, useRef } from 'react';
import { useDb } from '../db/context';
import { useClockStore } from './clock';
import { useClockRange } from './useClock';

const KEY = 'clock_offset_min';

export function ClockSync() {
  const { client, info, session } = useDb();
  const offset = useClockStore((s) => s.offset);
  const setOffset = useClockStore((s) => s.setOffset);
  const { range } = useClockRange();
  const latest = useRef({ session, range });
  const saved = useRef<string | undefined>(undefined);

  useEffect(() => {
    latest.current = { session, range };
  });

  // Restore when a workspace opens: `info` changes on open, load and reset, not when Lena acts.
  useEffect(() => {
    const { session: s, range: r } = latest.current;
    const stored = Number(s[KEY]);
    const minOffset = r.min - r.snapshot;
    saved.current = s[KEY];
    setOffset(Number.isFinite(stored) ? Math.max(stored, minOffset) : minOffset);
  }, [info, setOffset]);

  // Save after the clock stops moving (never in a read-only window).
  useEffect(() => {
    if (info.readOnly || String(offset) === saved.current) return;
    const timer = window.setTimeout(() => {
      saved.current = String(offset);
      void client.setSession(KEY, String(offset));
    }, 400);
    return () => window.clearTimeout(timer);
  }, [offset, client, info.readOnly]);

  return null;
}
