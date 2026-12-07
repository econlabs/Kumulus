/**
 * Replies Lena took out of the batch approval to read on their own (SPEC 12.1). They wait in their step as "Needs
 * you" until she ticks them again or sends them from the case.
 *
 * Kept for this window only: taking a reply out is a way of working through the batch, not a decision about the
 * case, so nothing is written to workspace.db and a reload starts with the whole batch again.
 */
import { create } from 'zustand';

interface BatchExclusions {
  excluded: ReadonlySet<string>;
  /** Take the cases out of the batch (true) or put them back (false). */
  exclude(ids: string[], out: boolean): void;
}

export const useBatchExclusions = create<BatchExclusions>((set) => ({
  excluded: new Set(),
  exclude: (ids, out) =>
    set((s) => {
      const next = new Set(s.excluded);
      ids.forEach((id) => (out ? next.add(id) : next.delete(id)));
      return { excluded: next };
    }),
}));
