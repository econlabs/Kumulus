/**
 * Short confirmations after an action ("Morning reset to 07:45"): the toast repeats the button's verb (17.7) and
 * is announced to screen readers. One at a time; it goes after a few seconds.
 */
import { create } from 'zustand';
import { useEffect } from 'react';
import { CircleCheck } from 'lucide-react';
import styles from './Toast.module.css';

interface ToastStore {
  message: string | null;
  show(message: string): void;
  clear(): void;
}

export const useToast = create<ToastStore>((set) => ({
  message: null,
  show: (message) => set({ message }),
  clear: () => set({ message: null }),
}));

export function Toaster() {
  const { message, clear } = useToast();
  useEffect(() => {
    if (!message) return;
    const timer = window.setTimeout(clear, 4000);
    return () => window.clearTimeout(timer);
  }, [message, clear]);
  return (
    <div className={styles.region} aria-live="polite">
      {message && (
        <div className={styles.toast}>
          <CircleCheck size={16} strokeWidth={1.75} aria-hidden="true" />
          {message}
        </div>
      )}
    </div>
  );
}
