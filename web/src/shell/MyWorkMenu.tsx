/**
 * "My work" (SPEC 14.2): download workspace.db, load a saved one, or start the morning again. Starting again offers
 * the download first and asks for confirmation, because it removes Lena's work from this browser.
 */
import { AlertDialog, DropdownMenu } from 'radix-ui';
import { Download, FolderOpen, Menu, RotateCcw } from 'lucide-react';
import { useRef, useState } from 'react';
import { useDb } from '../db/context';
import { useToast } from '../components/Toast';
import { useClockStore } from '../state/clock';
import { formatTime, toMin } from '../domain/time';
import { useData } from '../data/context';
import styles from './MyWorkMenu.module.css';

/** Save a blob under a file name (a temporary link; nothing leaves the browser). */
function saveFile(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}

export function MyWorkMenu() {
  const { client, info, reopened } = useDb();
  const { data } = useData();
  const show = useToast((s) => s.show);
  const setOffset = useClockStore((s) => s.setOffset);
  const fileInput = useRef<HTMLInputElement>(null);
  const [confirmReset, setConfirmReset] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const download = async () => {
    saveFile(await client.download(), 'workspace.db');
    show('Downloaded workspace.db');
  };

  const load = async (file: File | undefined) => {
    if (!file) return;
    try {
      await reopened(await client.load(file));
      setError(null);
      show(`Loaded ${file.name}`);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      if (fileInput.current) fileInput.current.value = '';
    }
  };

  const reset = async () => {
    await reopened(await client.reset());
    setOffset(0);
    setConfirmReset(false);
    show(`Morning reset to ${formatTime(toMin(data.meta.snapshot_at))}`);
  };

  return (
    <>
      <DropdownMenu.Root>
        <DropdownMenu.Trigger className={styles.trigger} aria-label="My work">
          <Menu size={18} strokeWidth={1.75} aria-hidden="true" />
          <span>My work</span>
        </DropdownMenu.Trigger>
        <DropdownMenu.Portal>
          <DropdownMenu.Content className={styles.menu} align="end" sideOffset={8}>
            <DropdownMenu.Item className={styles.item} onSelect={() => void download()}>
              <Download size={16} strokeWidth={1.75} aria-hidden="true" /> Download my work (workspace.db)
            </DropdownMenu.Item>
            <DropdownMenu.Item className={styles.item} disabled={info.readOnly} onSelect={() => fileInput.current?.click()}>
              <FolderOpen size={16} strokeWidth={1.75} aria-hidden="true" /> Load my work…
            </DropdownMenu.Item>
            <DropdownMenu.Separator className={styles.separator} />
            <DropdownMenu.Item className={styles.item} disabled={info.readOnly} onSelect={() => setConfirmReset(true)}>
              <RotateCcw size={16} strokeWidth={1.75} aria-hidden="true" /> Start the morning again
            </DropdownMenu.Item>
          </DropdownMenu.Content>
        </DropdownMenu.Portal>
      </DropdownMenu.Root>
      <input
        ref={fileInput}
        type="file"
        accept=".db,.sqlite,.sqlite3,application/vnd.sqlite3"
        hidden
        onChange={(e) => void load(e.target.files?.[0])}
      />
      {error && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
      <AlertDialog.Root open={confirmReset} onOpenChange={setConfirmReset}>
        <AlertDialog.Portal>
          <AlertDialog.Overlay className={styles.overlay} />
          <AlertDialog.Content className={styles.dialog}>
            <AlertDialog.Title asChild>
              <h2>Start the morning again?</h2>
            </AlertDialog.Title>
            <AlertDialog.Description className={styles.description}>
              Everything you recorded in this browser is removed and the clock goes back to the snapshot. Download your
              work first if you want to keep it or load it again later.
            </AlertDialog.Description>
            <div className={styles.buttons}>
              <AlertDialog.Cancel className={styles.secondary}>Cancel</AlertDialog.Cancel>
              <button type="button" className={styles.secondary} onClick={() => void download()}>
                Download my work
              </button>
              <AlertDialog.Action className={styles.primary} onClick={() => void reset()}>
                Start the morning again
              </AlertDialog.Action>
            </div>
          </AlertDialog.Content>
        </AlertDialog.Portal>
      </AlertDialog.Root>
    </>
  );
}
