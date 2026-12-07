/**
 * The line between the Claims list and the open case, which Lena drags to give the list more or less room (SPEC 11).
 *
 * An ARIA separator: drag it with the mouse, move it with the arrow keys (Shift for bigger steps, Home and End for the
 * bounds), double-click it to go back to the start. While dragging, only a CSS variable on the pane changes, so the
 * long list isn't rendered again on every pointer move; the share is stored once, when the pointer is let go.
 */
import { useRef, type KeyboardEvent, type PointerEvent } from 'react';
import { LIST_SHARE, shareAfterKey, shareAt } from '../../state/listSplit';
import styles from './SplitHandle.module.css';

/** The CSS variable on the pane that the grid columns read (ClaimsPage.module.css). */
export const SHARE_VAR = '--list-share';

interface Props {
  /** The list's current share of the width in percent. */
  share: number;
  /** Stores a new share (clamped by the store). */
  onChange(share: number): void;
  /** Id of the list section the separator resizes. */
  controls: string;
}

export function SplitHandle({ share, onChange, controls }: Props) {
  // The share while a drag is under way; null when no drag is running.
  const dragging = useRef<number | null>(null);

  // Shows a share on the pane and on the separator without a React render.
  const preview = (handle: HTMLElement, next: number) => {
    handle.parentElement?.style.setProperty(SHARE_VAR, String(next));
    handle.setAttribute('aria-valuenow', String(Math.round(next)));
  };

  // Starts a drag: the separator keeps the pointer, so the drag goes on over the list and the case.
  const onPointerDown = (e: PointerEvent<HTMLDivElement>) => {
    if (e.button !== 0) return;
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    e.currentTarget.focus();
    dragging.current = share;
    document.body.dataset.resizing = 'true';
  };

  // Follows the pointer: the share is the pointer's position across the pane.
  const onPointerMove = (e: PointerEvent<HTMLDivElement>) => {
    if (dragging.current === null) return;
    const pane = e.currentTarget.parentElement;
    if (!pane) return;
    const rect = pane.getBoundingClientRect();
    dragging.current = shareAt(e.clientX, rect.left, rect.width);
    preview(e.currentTarget, dragging.current);
  };

  // Ends a drag and stores where the line was let go.
  const onPointerEnd = (e: PointerEvent<HTMLDivElement>) => {
    if (dragging.current === null) return;
    const next = dragging.current;
    dragging.current = null;
    delete document.body.dataset.resizing;
    if (e.currentTarget.hasPointerCapture(e.pointerId)) e.currentTarget.releasePointerCapture(e.pointerId);
    onChange(next);
  };

  // Arrow keys, Home and End move the line; other keys pass through.
  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    const next = shareAfterKey(share, e.key, e.shiftKey);
    if (next === null) return;
    e.preventDefault();
    onChange(next);
  };

  return (
    <div
      role="separator"
      aria-orientation="vertical"
      aria-label="Width of the list"
      aria-controls={controls}
      aria-valuemin={LIST_SHARE.min}
      aria-valuemax={LIST_SHARE.max}
      aria-valuenow={Math.round(share)}
      aria-valuetext={`List ${Math.round(share)} % of the width`}
      title="Drag to give the list more or less room. Double-click to reset."
      tabIndex={0}
      className={styles.handle}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerEnd}
      onPointerCancel={onPointerEnd}
      onKeyDown={onKeyDown}
      onDoubleClick={() => onChange(LIST_SHARE.initial)}
    />
  );
}
