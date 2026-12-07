/**
 * One work item in the list (10.2): selection, status, due countdown, customer, damage, why it is here, the policy
 * link, the reply and the channel. Columns that don't fit next to an open case are hidden (container query); the
 * row keeps status, due, customer and channel. Done rows fade.
 */
import { Link } from 'react-router';
import type { RowInfo } from '../useClaimsList';
import type { Step } from '../../../domain/steps';
import { countdown, formatDue } from '../../../domain/time';
import { ChannelIcon, RuleBadge, StatusLabel, linkLabel, replyLabel, rulesIn } from '../format';
import styles from './ClaimTable.module.css';

interface ClaimRowProps {
  row: RowInfo;
  now: number;
  dueNowWindow: number;
  selected: boolean;
  open: boolean;
  onSelect(selected: boolean): void;
  selectable: boolean;
  /** The list's filters, kept when the case opens. */
  search: string;
  /** The row's work-plan step, shown as "Step 3" outside the work-plan tab (I26). */
  step?: Step;
}

export function ClaimRow({ row, now, dueNowWindow, selected, open, onSelect, selectable, search, step }: ClaimRowProps) {
  const { it, status, done, nextDue } = row;
  const link = linkLabel(it);
  const reply = replyLabel(row.reply);
  const reason = it.reasons[0] ?? '';
  const dueClass = nextDue === null ? '' : nextDue < now ? styles.overdue : nextDue - now <= dueNowWindow ? styles.soon : '';
  return (
    <div role="row" className={`${styles.row} ${done ? styles.done : ''} ${open ? styles.open : ''}`} aria-current={open ? 'true' : undefined} data-item={it.id}>
      <div role="cell" className={styles.select}>
        <input
          type="checkbox"
          checked={selected}
          disabled={!selectable}
          onChange={(e) => onSelect(e.target.checked)}
          aria-label={`Select ${it.customer.name}`}
          title={selectable ? undefined : 'Only rows that are ready (no block flag, nothing to fill in) can be selected'}
        />
      </div>
      <div role="cell" className={styles.status}>
        <StatusLabel status={status} />
      </div>
      <div role="cell" className={`${styles.due} ${dueClass} tabular`} title={nextDue === null ? 'No open deadline' : formatDue(nextDue, now)}>
        {nextDue === null ? '–' : countdown(nextDue, now)}
      </div>
      <div role="cell" className={styles.customer}>
        <Link to={{ pathname: `/claims/${it.id}`, search }} className={styles.name}>
          {it.customer.name}
        </Link>
        <span className={styles.ids}>
          {it.id}
          {step && (
            <span className={styles.chip} title={`Work plan: ${step.n} ${step.title}`}>
              Step {step.n}
            </span>
          )}
          {it.duplicate_claim_ids.length > 0 && <span className={styles.chip}>+{it.duplicate_claim_ids.length} merged</span>}
          {row.hold && <span className={styles.chip}>on hold</span>}
          {row.excluded && !done && <span className={styles.chip}>out of the batch</span>}
        </span>
      </div>
      <div role="cell" className={styles.damage}>{it.headline}</div>
      <div role="cell" className={styles.why}>
        <span className={styles.reason}>{reason}</span>
        <span className={styles.badges}>
          {rulesIn(reason).map((r) => (
            <RuleBadge key={r} rule={r} />
          ))}
        </span>
      </div>
      <div role="cell" className={`${styles.link} ${link.tone === 'attention' ? styles.attention : ''}`}>{link.text}</div>
      <div role="cell" className={styles.reply}>{reply ?? '–'}</div>
      <div role="cell" className={styles.channel}>
        <ChannelIcon channel={it.reply_channel} />
      </div>
    </div>
  );
}
