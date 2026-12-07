/**
 * The split of the Claims pane: how much of the width the list takes, in percent, next to the open case (SPEC 11).
 *
 * Lena drags the line between list and case, or moves it with the arrow keys. The share is a UI preference only
 * (kept in localStorage with the other list preferences, 14.2); these bounds keep both sides usable. Pure functions,
 * so the rules are tested without a browser.
 */

/** Bounds and start value of the list's share of the width, in percent. 40 matches the former fixed 2 : 3 split. */
export const LIST_SHARE = { min: 30, max: 75, initial: 40 } as const;

/** One arrow key moves the line by this many percent; with Shift by the larger step. */
const STEP = 2;
const BIG_STEP = 10;

/** Keeps a share inside the bounds; anything that isn't a number (an old or broken preference) falls back to the start. */
export function clampShare(share: number): number {
  if (!Number.isFinite(share)) return LIST_SHARE.initial;
  return Math.round(Math.min(LIST_SHARE.max, Math.max(LIST_SHARE.min, share)) * 10) / 10;
}

/** The share at a pointer position: x is the pointer, left and width describe the pane it divides. */
export function shareAt(x: number, left: number, width: number): number {
  if (width <= 0) return LIST_SHARE.initial;
  return clampShare(((x - left) / width) * 100);
}

/**
 * The share after a key on the separator, or null when the key doesn't move it.
 * Arrows move it (Shift for the larger step), Home and End jump to the bounds (the ARIA separator pattern).
 */
export function shareAfterKey(share: number, key: string, shift: boolean): number | null {
  const step = shift ? BIG_STEP : STEP;
  switch (key) {
    case 'ArrowLeft':
      return clampShare(share - step);
    case 'ArrowRight':
      return clampShare(share + step);
    case 'Home':
      return LIST_SHARE.min;
    case 'End':
      return LIST_SHARE.max;
    default:
      return null;
  }
}
