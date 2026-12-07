/**
 * A dialog for an action that needs a few words or a date (hold, call note, handover text …): a title, what will
 * happen, the fields, and one button that names the action. Escape and Cancel close it without recording anything.
 */
import { Dialog as Radix } from 'radix-ui';
import type { ReactNode } from 'react';
import { Button } from './Button';
import styles from './Dialog.module.css';

interface DialogProps {
  open: boolean;
  onOpenChange(open: boolean): void;
  title: string;
  description?: ReactNode;
  children?: ReactNode;
  confirm: string;
  /** Why the action can't be confirmed yet (shown next to the disabled button), or null. */
  blocked?: string | null;
  onConfirm(): void;
  /** For a text that goes out (handover, lawyer): a wide dialog; its field is a GrowingTextarea. */
  wide?: boolean;
}

export function Dialog({ open, onOpenChange, title, description, children, confirm, blocked = null, onConfirm, wide = false }: DialogProps) {
  return (
    <Radix.Root open={open} onOpenChange={onOpenChange}>
      <Radix.Portal>
        <Radix.Overlay className={styles.overlay} />
        {/* Without a description Radix needs aria-describedby={undefined} to know none is intended. */}
        <Radix.Content className={`${styles.dialog} ${wide ? styles.wide : ''}`} {...(description ? {} : { 'aria-describedby': undefined })}>
          <Radix.Title asChild>
            <h2 className={styles.title}>{title}</h2>
          </Radix.Title>
          {description && <Radix.Description className={styles.description}>{description}</Radix.Description>}
          <div className={styles.body}>{children}</div>
          <div className={styles.buttons}>
            {blocked && <span className={styles.blocked}>{blocked}</span>}
            <Radix.Close asChild>
              <Button variant="quiet">Cancel</Button>
            </Radix.Close>
            <Button variant="primary" disabled={Boolean(blocked)} onClick={onConfirm}>
              {confirm}
            </Button>
          </div>
        </Radix.Content>
      </Radix.Portal>
    </Radix.Root>
  );
}
