/**
 * The log (14.6): one row per action, newest first, with the simulated time (the real time on hover), the case and
 * customer (a link that opens it), what was done, the text that went out, the batch, and Undo while nothing later
 * on the same case depends on it. Filters by kind, audience, step and batch live in the URL.
 */
import { useSearchParams, Link } from 'react-router';
import { useData } from '../../data/context';
import { useDb } from '../../db/context';
import { useActions } from '../claims/useActions';
import { describe, KIND_LABELS } from '../../copy/activity';
import { channelLabel } from '../../copy/channels';
import type { ActivityKind, Audience } from '../../domain/activity';
import { formatDueShort, formatTime } from '../../domain/time';
import { useClock } from '../../state/useClock';
import { Button } from '../../components/Button';
import type { Activity, LogRow } from './useActivity';
import styles from './ActivityLog.module.css';

const AUDIENCES: { id: Audience | ''; label: string }[] = [
  { id: '', label: 'All' },
  { id: 'customer', label: 'To customers' },
  { id: 'outside', label: 'To others outside' },
  { id: 'internal', label: 'Internal' },
];

export function ActivityLog({ activity, labels }: { activity: Activity; labels: Record<string, string> }) {
  const { data, plan } = useData();
  const { info } = useDb();
  const clock = useClock();
  const actions = useActions();
  const [params, setParams] = useSearchParams();
  const { rows, filters, recorded } = activity;

  /** Set or clear one filter in the URL. */
  const setFilter = (key: string, value: string | null) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next);
  };

  const batchRows = filters.batch ? rows.filter((r) => r.e.batchId === filters.batch && !r.e.undone && r.e.type !== 'undo') : [];
  const batchUndoable = batchRows.length > 0 && batchRows.every((r) => r.undoable);
  const undoBatch = () => actions.undoMany(batchRows.map((r) => r.e.id));

  return (
    <section className={styles.log} aria-labelledby="log-title">
      <div className={styles.bar}>
        <h2 id="log-title" className={styles.title}>
          Log
        </h2>
        <div role="radiogroup" aria-label="Who it reached" className={styles.segments}>
          {AUDIENCES.map((a) => (
            <button
              key={a.id || 'all'}
              type="button"
              role="radio"
              aria-checked={(filters.audience ?? '') === a.id}
              className={styles.segment}
              onClick={() => setFilter('to', a.id || null)}
            >
              {a.label}
            </button>
          ))}
        </div>
        <label className={styles.select}>
          Kind
          <select value={filters.kind ?? ''} onChange={(e) => setFilter('kind', e.target.value || null)}>
            <option value="">All kinds</option>
            {(Object.keys(KIND_LABELS) as ActivityKind[]).map((k) => (
              <option key={k} value={k}>
                {KIND_LABELS[k]}
              </option>
            ))}
          </select>
        </label>
        <label className={styles.select}>
          Step
          <select value={filters.step ?? ''} onChange={(e) => setFilter('step', e.target.value || null)}>
            <option value="">All steps</option>
            {plan.map((s) => (
              <option key={s.id} value={s.id}>
                {s.n} {s.title}
              </option>
            ))}
          </select>
        </label>
        {filters.batch && (
          <button type="button" className={styles.chip} onClick={() => setFilter('batch', null)} aria-label={`Remove filter batch ${filters.batch}`}>
            Batch {filters.batch} ×
          </button>
        )}
      </div>
      <p className={styles.count}>
        {rows.length} of {recorded} recorded {recorded === 1 ? 'action' : 'actions'}
        {batchUndoable && !info.readOnly && (
          <Button variant="quiet" onClick={() => void undoBatch()}>
            Undo the whole batch ({batchRows.length})
          </Button>
        )}
      </p>
      {recorded === 0 ? (
        <p className={styles.empty}>
          Nothing recorded yet. Every reply, handover, call and decision appears here as you work, with the time on the
          clock.
        </p>
      ) : rows.length === 0 ? (
        <p className={styles.empty}>No action matches these filters.</p>
      ) : (
        <ol className={styles.rows}>
          {rows.map((r) => (
            <Row key={r.e.id} row={r} now={clock.now} labels={labels} readOnly={info.readOnly} onUndo={() => void actions.undo(r.e.id)} rules={data.rules.workspace} onBatch={(b) => setFilter('batch', b)} />
          ))}
        </ol>
      )}
    </section>
  );
}

interface RowProps {
  row: LogRow;
  now: number;
  labels: Record<string, string>;
  readOnly: boolean;
  onUndo(): void;
  onBatch(batchId: string): void;
  rules: Parameters<typeof describe>[1];
}

/** One action: time, case, what was done (with the text in a disclosure), batch, undo. */
function Row({ row, now, labels, readOnly, onUndo, onBatch, rules }: RowProps) {
  const { e, it, undoable, undoneBy } = row;
  const text = e.message?.body ?? e.handover?.body ?? (typeof e.payload.text === 'string' ? e.payload.text : null);
  // The address a message went to, unless the line already says it (the app, or the team of a handover).
  const recipient = e.message?.recipient ?? null;
  const to = recipient && recipient !== channelLabel(e.message!.channel) ? recipient : null;
  return (
    <li className={`${styles.row} ${e.undone ? styles.undone : ''} ${e.type === 'undo' ? styles.undoRow : ''}`}>
      <time className={`${styles.time} tabular`} dateTime={new Date(e.at * 60_000).toISOString().slice(0, 16)} title={`Real time: ${e.atReal}`}>
        {formatDueShort(e.at, now)}
      </time>
      <div className={styles.case}>
        {it ? (
          <Link to={`/claims/${it.id}`}>{it.customer.name}</Link>
        ) : (
          <span className={styles.noCase}>{e.type === 'approve_answer' ? 'All replies of the type' : e.itemId ? 'Case not in this data' : '–'}</span>
        )}
        <span className={styles.id}>{it?.id ?? e.itemId ?? ''}</span>
      </div>
      <div className={styles.what}>
        <p>
          {describe(e, rules, labels)}
          {to && <span className={styles.to}> · to {to}</span>}
        </p>
        {text && (
          <details>
            <summary>{e.message ? 'The text that went out' : e.handover ? 'The handover' : 'The approved answer'}</summary>
            <pre className={styles.text}>{text}</pre>
          </details>
        )}
        {e.undone && undoneBy && <p className={styles.note}>Undone at {formatTime(undoneBy.at)}.</p>}
      </div>
      <div className={styles.batch}>
        {e.batchId && (
          <button type="button" className={styles.batchLink} onClick={() => onBatch(e.batchId!)} title="Show this batch only">
            Batch of {e.batchId.split('-').at(-1)}
          </button>
        )}
      </div>
      <div className={styles.undo}>
        {undoable && !readOnly ? (
          <Button variant="quiet" onClick={onUndo}>
            Undo
          </Button>
        ) : !e.undone && e.type !== 'undo' && !undoable ? (
          <span className={styles.note} title="A later action on the same case depends on it: undo that first.">
            Later action stands
          </span>
        ) : null}
      </div>
    </li>
  );
}
