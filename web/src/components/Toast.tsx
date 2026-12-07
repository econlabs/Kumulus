/**
 * Short confirmations after an action ("Sent", "Morning reset to 07:45"): the toast repeats the button's verb (17.7)
 * and is announced to screen readers. One at a time. With an "Undo", it stays 10 seconds (I8); otherwise 4.
 */
import { create } from 'zustand';
import { useEffect } from 'react';
import { CircleCheck } from 'lucide-react';
import styles from './Toast.module.css';

interface ToastAction {
  label: string;
  run(): void;
}

interface ToastStore {
  message: string | null;
  action: ToastAction | null;
  /** A new toast replaces the current one. */
  show(message: string, action?: ToastAction): void;
  clear(): void;
}

export const useToast = create<ToastStore>((set) => ({
  message: null,
  action: null,
  show: (message, action) => set({ message, action: action ?? null }),
  clear: () => set({ message: null, action: null }),
}));

export function Toaster() {
  const { message, action, clear } = useToast();
  useEffect(() => {
    if (!message) return;
    const timer = window.setTimeout(clear, action ? 10_000 : 4_000);
    return () => window.clearTimeout(timer);
  }, [message, action, clear]);
  return (
    <div className={styles.region} aria-live="polite">
      {message && (
        <div className={styles.toast}>
          <CircleCheck size={16} strokeWidth={1.75} aria-hidden="true" />
          <span>{message}</span>
          {action && (
            <button
              type="button"
              className={styles.action}
              onClick={() => {
                action.run();
                clear();
              }}
            >
              {action.label}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
