/**
 * Batch approval (SPEC 12.1, decision D7), the right side of `#/claims/batch`: the standard hail replies, what every
 * one of them has (from the pipeline's batch criteria), a few samples to read in full, and one approval for all.
 *
 * Lena unticks a reply in the list to read it on its own; it waits in its step as "Needs you". The replies go out in
 * one transaction with a shared batch id, with "Undo all" for 10 seconds and in Activity afterwards.
 */
import { CircleCheck } from 'lucide-react';
import { useMemo, useState } from 'react';
import { Link } from 'react-router';
import { useData } from '../../../data/context';
import { useDb } from '../../../db/context';
import { useClock } from '../../../state/useClock';
import { useBatchExclusions } from '../../../state/batchExclusions';
import { perChannel, sample, splitBatch } from '../../../domain/batch';
import { formatTime } from '../../../domain/time';
import { channelLabel } from '../../../copy/channels';
import { Button } from '../../../components/Button';
import { WithTerms } from '../../../components/WithTerms';
import type { ClaimsList } from '../useClaimsList';
import { batchId, replyToSend, type Actions } from '../useActions';
import { Sample } from './Sample';
import styles from './BatchPanel.module.css';

/** How many samples to show at a time. */
const SAMPLES = 5;

export function BatchPanel({ list, actions }: { list: ClaimsList; actions: Actions }) {
  const { data } = useData();
  const { workspace, info } = useDb();
  const clock = useClock();
  const exclude = useBatchExclusions((s) => s.exclude);
  const [seed, setSeed] = useState(1);
  const [sending, setSending] = useState(false);

  const split = useMemo(() => splitBatch(list.rows.values()), [list.rows]);
  const included = split.included;
  const samples = useMemo(() => sample(included, SAMPLES, seed), [included, seed]);
  const channels = perChannel(included);
  const { batch } = data.summary;
  const all = batch.criteria.filter((c) => c.kind === 'all');
  const info_ = batch.criteria.filter((c) => c.kind === 'info');

  // The latest batch Lena sent from here, for the line after sending.
  const lastBatch = useMemo(() => {
    const sent = workspace.log.filter((a) => a.type === 'send_reply' && a.batchId);
    const last = sent.at(-1);
    return last ? { id: last.batchId!, at: last.at, count: sent.filter((a) => a.batchId === last.batchId).length } : null;
  }, [workspace.log]);

  const send = async () => {
    setSending(true);
    try {
      await actions.sendReplies(included.map(replyToSend), batchId(clock.now, included.length));
    } finally {
      setSending(false);
    }
  };

  const n = included.length;
  // The Dekra requests still open on the replies in the batch; the approval sends them first (useActions sendReplies).
  const dekra = included.filter((r) => r.openRequired.some((a) => a.key === 'handover-dekra')).length;
  const reason = info.readOnly ? 'Open in another tab: nothing can be sent from here.' : n === 0 ? 'No reply is in the batch now.' : null;
  return (
    <article className={styles.panel} aria-labelledby="batch-title">
      <header className={styles.head}>
        <h2 id="batch-title" className={styles.title}>
          Ready for batch approval
        </h2>
        <p className={styles.lead}>
          {n > 0
            ? `${n} standard hail ${n === 1 ? 'reply' : 'replies'}. Every check passes, and none needs a decision.` +
              (dekra > 0 ? ` Each reply says Dekra will be in touch, so its Dekra request (R6) goes out first: ${dekra === n ? 'all' : dekra} with the batch.` : '')
            : 'Nothing left to approve in the batch.'}
          {split.excluded.length > 0 &&
            ` ${split.excluded.length} taken out: ${split.excluded.length === 1 ? 'it waits' : 'they wait'} in ${split.excluded.length === 1 ? 'its' : 'their'} step as Needs you; tick ${split.excluded.length === 1 ? 'it' : 'them'} in the list to put ${split.excluded.length === 1 ? 'it' : 'them'} back.`}
          {split.needYou.length > 0 && ` ${split.needYou.length} need you first: open them from the list.`}
        </p>
        {lastBatch && (
          <p className={styles.sent}>
            <CircleCheck size={15} strokeWidth={2} aria-hidden="true" /> Sent {lastBatch.count} {lastBatch.count === 1 ? 'reply' : 'replies'} in one batch at{' '}
            {formatTime(lastBatch.at)} (simulated). <Link to={`/activity?batch=${encodeURIComponent(lastBatch.id)}`}>See the batch in Activity</Link>
          </p>
        )}
      </header>

      <section className={styles.criteria} aria-labelledby="criteria-title">
        <h3 id="criteria-title">What every one of them has</h3>
        <ul>
          {all.map((c) => (
            <li key={c.id}>
              <CircleCheck size={15} strokeWidth={2} aria-hidden="true" />
              <span>
                <WithTerms text={c.label} />
              </span>
            </li>
          ))}
        </ul>
        {info_.map((c) => (
          <p key={c.id} className={styles.info}>
            {c.label}: {c.holds} of {batch.count}.
          </p>
        ))}
        {batch.auto_send_allowed && (
          <p className={styles.autonomy}>
            Under the autonomy policy the AI may send these alone (<Link to="/how/autonomy">How it works</Link>); today you
            approve the batch.
          </p>
        )}
      </section>

      {n > 0 && (
        <section className={styles.samples} aria-labelledby="samples-title">
          <div className={styles.samplesHead}>
            <h3 id="samples-title">Samples</h3>
            {n > SAMPLES && (
              <Button variant="quiet" onClick={() => setSeed((s) => s + 1)}>
                Show {SAMPLES} others
              </Button>
            )}
          </div>
          {samples.map((r) => (
            <Sample key={r.it.id} row={r} onTakeOut={() => exclude([r.it.id], true)} readOnly={info.readOnly} />
          ))}
        </section>
      )}

      <footer className={styles.footer}>
        <label className={styles.all}>
          <input
            type="checkbox"
            checked={n > 0 && split.excluded.length === 0}
            disabled={n + split.excluded.length === 0}
            onChange={(e) => exclude([...included, ...split.excluded].map((r) => r.it.id), !e.target.checked)}
          />
          <span>
            All {n + split.excluded.length}
            {split.excluded.length > 0 && `, ${n} in the batch`}
            {channels.length > 0 && ` (by channel: ${channels.map(([c, k]) => `${channelLabel(c)} ${k}`).join(', ')})`}
          </span>
        </label>
        <Button variant="primary" disabled={Boolean(reason) || sending} onClick={() => void send()}>
          Send {n} {n === 1 ? 'reply' : 'replies'} (simulated)
        </Button>
        {reason && <span className={styles.reason}>{reason}</span>}
      </footer>
    </article>
  );
}
