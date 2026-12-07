/**
 * One work item in the list (10.2): selection, status, due countdown, customer, damage, why it is here and the reply.
 * The policy link is a mark next to the claim id only where the tool made it (from the export it is the normal case);
 * the reply shows its channel, where it comes from (Claude, a template, Lena) and how many parts are left to fill in,
 * as icons with the words on hover (I30). Columns that don't fit next to an open case are hidden (container query);
 * the row keeps status, due, customer and reply. Done rows fade.
 */
import { Link } from 'react-router';
import { FilePen, FileText, Link2, PencilLine, Repeat2, Sparkles, Unlink } from 'lucide-react';
import type { RowInfo } from '../useClaimsList';
import type { Step } from '../../../domain/steps';
import { countdown, formatDue } from '../../../domain/time';
import { openSlotCount } from '../../../domain/placeholders';
import { ChannelIcon, RuleBadge, StatusLabel, linkLabel, replyLabel, rulesIn } from '../format';
import { channelLabel } from '../../../copy/channels';
import styles from './ClaimTable.module.css';

/** The reply's origin as an icon: Claude, a template, Lena's edit, her own text resent, an approved answer. */
function OriginIcon({ row }: { row: RowInfo }) {
  const { msg, source } = row.reply;
  if (!msg && source !== 'lena') return null;
  const Icon =
    source === 'lena' ? PencilLine : source === 'answers' ? FilePen : msg?.origin === 'claude' ? Sparkles : msg?.origin === 'resend_of_lena_message' ? Repeat2 : FileText;
  return <Icon size={15} strokeWidth={1.75} aria-hidden="true" />;
}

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
  const toFill = openSlotCount(row.reply.text);
  // The reply cell's words, for hover and screen readers: channel, origin, parts left to fill in.
  const replyWords = [channelLabel(it.reply_channel), reply ?? 'no reply prepared'].join(' · ');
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
          title={selectable ? undefined : 'Only rows that are ready can be selected: no block flag, nothing to fill in, no step of yours open first'}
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
          {link.text !== 'Export' && (
            <span className={`${styles.chip} ${link.tone === 'attention' ? styles.attention : ''}`} title={`Policy link: ${link.text}`}>
              {link.text === 'No policy' ? <Unlink size={11} aria-hidden="true" /> : <Link2 size={11} aria-hidden="true" />}
              {link.text === 'No policy' ? ' No policy' : link.tone === 'attention' ? ' Link to confirm' : ' Linked by tool'}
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
      <div role="cell" className={styles.replyCell} title={replyWords}>
        <ChannelIcon channel={it.reply_channel} />
        <OriginIcon row={row} />
        {toFill > 0 && <span className={styles.toFill}>{toFill}</span>}
        <span className="visually-hidden">{replyWords}</span>
      </div>
    </div>
  );
}
