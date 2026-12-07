/**
 * Preferences of the Claims list: sort, whether done rows show (SPEC 10), how wide the list is next to the open case
 * and which evidence cards of a case Lena keeps open (11). Only UI preferences are kept in localStorage (14.2);
 * losing them costs nothing. Case data never lives here (I3).
 */
import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { SortBy } from '../domain/sorting';
import { clampShare, LIST_SHARE } from './listSplit';

interface ClaimsPrefs {
  sort: SortBy;
  showDone: boolean;
  /** Groups Lena collapsed, by list and group id ("plan:no_action"); "On hold" starts collapsed. */
  collapsed: string[];
  /** The list's share of the pane's width in percent while a case is open (dragged by Lena, see listSplit.ts). */
  listShare: number;
  /**
   * Evidence cards of the case Lena opened or closed herself ("why", "rules", "history", "policy" -> open). A card she
   * never touched follows the layout's default (I31): next to the work in a wide case view, folded below it in a narrow one.
   */
  folds: Record<string, boolean>;
  setSort(sort: SortBy): void;
  setShowDone(showDone: boolean): void;
  toggleCollapsed(key: string): void;
  setListShare(share: number): void;
  setFold(id: string, open: boolean): void;
}

export const useClaimsPrefs = create<ClaimsPrefs>()(
  persist(
    (set) => ({
      sort: 'urgency',
      showDone: true,
      collapsed: [],
      listShare: LIST_SHARE.initial,
      folds: {},
      setSort: (sort) => set({ sort }),
      setShowDone: (showDone) => set({ showDone }),
      toggleCollapsed: (key) =>
        set((s) => ({ collapsed: s.collapsed.includes(key) ? s.collapsed.filter((k) => k !== key) : [...s.collapsed, key] })),
      setListShare: (share) => set({ listShare: clampShare(share) }),
      setFold: (id, open) => set((s) => ({ folds: { ...s.folds, [id]: open } })),
    }),
    {
      name: 'kumulus.claims.prefs',
      // Version 3 (I30, I31): one list, so the stored tab is dropped; the evidence cards follow the layout until Lena
      // opens or closes one (a list of open cards from a development build becomes the record).
      version: 3,
      migrate: (stored) => {
        const { group: _tab, folds, ...prefs } = (stored ?? {}) as Partial<ClaimsPrefs> & { group?: unknown; folds?: unknown };
        const record = Array.isArray(folds) ? Object.fromEntries(folds.map((id) => [String(id), true])) : (folds ?? {});
        return { ...prefs, folds: record } as ClaimsPrefs;
      },
    },
  ),
);
