/** The handover for a colleague taking over (14.6, E4), as plain text to copy into a mail or a chat. */
import { Copy } from 'lucide-react';
import { useToast } from '../../components/Toast';
import { Button } from '../../components/Button';
import { Panel } from '../../components/Panel';
import styles from './SidePanels.module.css';

export function HandoverPanel({ text }: { text: string }) {
  const show = useToast((s) => s.show);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      show('Copied the handover');
    } catch {
      show('The browser did not allow copying: select the text and copy it yourself');
    }
  };
  return (
    <Panel label="Handover" title="For a colleague taking over">
      <pre className={styles.handover} tabIndex={0} aria-label="Handover text">
        {text}
      </pre>
      <Button icon={<Copy size={16} strokeWidth={1.75} aria-hidden="true" />} onClick={() => void copy()}>
        Copy the handover
      </Button>
    </Panel>
  );
}
