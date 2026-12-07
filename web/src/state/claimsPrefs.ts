/**
 * Preferences of the Claims list: grouping tab, sort and whether done rows show (SPEC 10). Only UI preferences are
 * kept in localStorage (14.2); losing them costs nothing. Case data never lives here (I3).
 */
import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { GroupBy } from '../domain/grouping';
import type { SortBy } from '../domain/sorting';

interface ClaimsPrefs {
  group: GroupBy;
  sort: SortBy;
  showDone: boolean;
  /** Groups Lena collapsed, by tab and group id ("plan:no_action"); "On hold" starts collapsed. */
  collapsed: string[];
  setGroup(group: GroupBy): void;
  setSort(sort: SortBy): void;
  setShowDone(showDone: boolean): void;
  toggleCollapsed(key: string): void;
}

export const useClaimsPrefs = create<ClaimsPrefs>()(
  persist(
    (set) => ({
      group: 'plan',
      sort: 'urgency',
      showDone: true,
      collapsed: [],
      setGroup: (group) => set({ group }),
      setSort: (sort) => set({ sort }),
      setShowDone: (showDone) => set({ showDone }),
      toggleCollapsed: (key) =>
        set((s) => ({ collapsed: s.collapsed.includes(key) ? s.collapsed.filter((k) => k !== key) : [...s.collapsed, key] })),
    }),
    { name: 'kumulus.claims.prefs', version: 1 },
  ),
);
