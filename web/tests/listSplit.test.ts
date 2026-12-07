/**
 * The split of the Claims pane (SPEC 11): the list's share stays within its bounds whether Lena drags the line,
 * moves it with the keyboard or an old preference holds a value out of range.
 */
import { describe, expect, it } from 'vitest';
import { clampShare, LIST_SHARE, shareAfterKey, shareAt } from '../src/state/listSplit';

describe('list share', () => {
  it('starts at the former 2 : 3 split and keeps bad values inside the bounds', () => {
    expect(LIST_SHARE.initial).toBe(40);
    expect(clampShare(10)).toBe(LIST_SHARE.min);
    expect(clampShare(99)).toBe(LIST_SHARE.max);
    expect(clampShare(Number.NaN)).toBe(LIST_SHARE.initial);
    expect(clampShare(55.555)).toBe(55.6);
  });

  it('follows the pointer across the pane', () => {
    // A pane from x = 100 to x = 1100: the pointer at 700 gives the list 60 %.
    expect(shareAt(700, 100, 1000)).toBe(60);
    expect(shareAt(150, 100, 1000)).toBe(LIST_SHARE.min);
    expect(shareAt(1090, 100, 1000)).toBe(LIST_SHARE.max);
    expect(shareAt(500, 0, 0)).toBe(LIST_SHARE.initial);
  });

  it('moves with the arrow keys, jumps with Home and End, and ignores other keys', () => {
    expect(shareAfterKey(40, 'ArrowRight', false)).toBe(42);
    expect(shareAfterKey(40, 'ArrowLeft', true)).toBe(30);
    expect(shareAfterKey(74, 'ArrowRight', true)).toBe(LIST_SHARE.max);
    expect(shareAfterKey(50, 'Home', false)).toBe(LIST_SHARE.min);
    expect(shareAfterKey(50, 'End', false)).toBe(LIST_SHARE.max);
    expect(shareAfterKey(50, 'Enter', false)).toBeNull();
  });
});
