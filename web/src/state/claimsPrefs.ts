/**
 * Preferences of the Claims list: grouping tab, sort, whether done rows show (SPEC 10) and how wide the list is next
 * to the open case (11). Only UI preferences are kept in localStorage (14.2); losing them costs nothing. Case data
 * never lives here (I3).
 */
import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import { isGroupBy, type GroupBy } from '../domain/grouping';
import type { SortBy } from '../domain/sorting';
import { clampShare, LIST_SHARE } from './listSplit';

interface ClaimsPrefs {
  group: GroupBy;
  sort: SortBy;
  showDone: boolean;
  /** Groups Lena collapsed, by tab and group id ("plan:no_action"); "On hold" starts collapsed. */
  collapsed: string[];
  /** The list's share of the pane's width in percent while a case is open (dragged by Lena, see listSplit.ts). */
  listShare: number;
  setGroup(group: GroupBy): void;
  setSort(sort: SortBy): void;
  setShowDone(showDone: boolean): void;
  toggleCollapsed(key: string): void;
  setListShare(share: number): void;
}

export const useClaimsPrefs = create<ClaimsPrefs>()(
  persist(
    (set) => ({
      group: 'plan',
      sort: 'urgency',
      showDone: true,
      collapsed: [],
      listShare: LIST_SHARE.initial,
      setGroup: (group) => set({ group }),
      setSort: (sort) => set({ sort }),
      setShowDone: (showDone) => set({ showDone }),
      toggleCollapsed: (key) =>
        set((s) => ({ collapsed: s.collapsed.includes(key) ? s.collapsed.filter((k) => k !== key) : [...s.collapsed, key] })),
      setListShare: (share) => set({ listShare: clampShare(share) }),
    }),
    {
      name: 'kumulus.claims.prefs',
      // Version 2 (I26): the tabs Channel, Coverage and Location are gone; a stored one falls back to the work plan.
      version: 2,
      migrate: (stored) => {
        const prefs = (stored ?? {}) as Partial<ClaimsPrefs>;
        return { ...prefs, group: isGroupBy(prefs.group) ? prefs.group : 'plan' } as ClaimsPrefs;
      },
    },
  ),
);
