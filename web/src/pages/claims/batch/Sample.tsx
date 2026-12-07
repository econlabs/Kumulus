/**
 * One sample of the batch (12.1): who and where, why the reply is standard, the opening of the text; opened, the
 * whole text as it would go out, with its check, and the way to take it out of the batch.
 */
import { CircleCheck } from 'lucide-react';
import { Link } from 'react-router';
import { channelLabel } from '../../../copy/channels';
import { Button } from '../../../components/Button';
import type { RowInfo } from '../useClaimsList';
import styles from './BatchPanel.module.css';

/** The first words of a reply after the greeting, for the closed sample. */
function opening(text: string): string {
  const body = text.split('\n').filter((l) => l.trim() && !/^(Hello|Dear|Hi)\b/.test(l.trim()))[0] ?? '';
  return body.length > 90 ? `${body.slice(0, 88).trimEnd()}…` : body;
}

export function Sample({ row, onTakeOut, readOnly }: { row: RowInfo; onTakeOut(): void; readOnly: boolean }) {
  const { it, reply } = row;
  const merged = it.duplicate_claim_ids.length;
  return (
    <details className={styles.sample}>
      <summary>
        <span className={styles.who}>
          {it.customer.name}, {it.id} ({channelLabel(it.reply_channel)}).
        </span>{' '}
        {merged > 0 && <span className={styles.merged}>Reported {merged + 1} times, merged. </span>}
        <q>{opening(reply.text)}</q>
      </summary>
      <div className={styles.full}>
        <p className={styles.to}>
          To {it.customer.contact || '–'} · {reply.msg?.subject ?? 'No subject'}
        </p>
        <pre className={styles.text}>{reply.text}</pre>
        <p className={styles.passes}>
          <CircleCheck size={15} strokeWidth={2} aria-hidden="true" /> Every check passes
          {reply.msg?.check?.category ? ` (${reply.msg.check.category.replaceAll('_', ' ')})` : ''}.
        </p>
        <div className={styles.sampleActions}>
          <Link to={`/claims/${it.id}`}>Open the case</Link>
          <Button variant="quiet" disabled={readOnly} onClick={onTakeOut}>
            Take it out of the batch
          </Button>
        </div>
      </div>
    </details>
  );
}
