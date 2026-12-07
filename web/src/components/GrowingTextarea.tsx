/**
 * A text field that grows with its text, so a message Lena checks before it goes out reads whole, without scrolling
 * inside the field (Max, 7 Dec: "make the text field bigger"). Past the CSS max-height it scrolls after all.
 */
import { useLayoutEffect, useRef, type TextareaHTMLAttributes } from 'react';

export function GrowingTextarea(props: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const ref = useRef<HTMLTextAreaElement>(null);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    // Measure from 'auto' so the field can also shrink; scrollHeight leaves out the border, so add it back.
    el.style.height = 'auto';
    el.style.height = `${el.scrollHeight + el.offsetHeight - el.clientHeight}px`;
  }, [props.value]);
  return <textarea ref={ref} {...props} />;
}
