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
  /** Evidence cards of the case she keeps open ("why", "rules", "history"); folded by default (I31). */
  folds: string[];
  setSort(sort: SortBy): void;
  setShowDone(showDone: boolean): void;
  toggleCollapsed(key: string): void;
  setListShare(share: number): void;
  toggleFold(id: string): void;
}

export const useClaimsPrefs = create<ClaimsPrefs>()(
  persist(
    (set) => ({
      sort: 'urgency',
      showDone: true,
      collapsed: [],
      listShare: LIST_SHARE.initial,
      folds: [],
      setSort: (sort) => set({ sort }),
      setShowDone: (showDone) => set({ showDone }),
      toggleCollapsed: (key) =>
        set((s) => ({ collapsed: s.collapsed.includes(key) ? s.collapsed.filter((k) => k !== key) : [...s.collapsed, key] })),
      setListShare: (share) => set({ listShare: clampShare(share) }),
      toggleFold: (id) => set((s) => ({ folds: s.folds.includes(id) ? s.folds.filter((f) => f !== id) : [...s.folds, id] })),
    }),
    {
      name: 'kumulus.claims.prefs',
      // Version 3 (I30): one list, so the stored tab is dropped; evidence cards start folded.
      version: 3,
      migrate: (stored) => {
        const { group: _tab, ...prefs } = (stored ?? {}) as Partial<ClaimsPrefs> & { group?: unknown };
        return { folds: [], ...prefs } as ClaimsPrefs;
      },
    },
  ),
);
