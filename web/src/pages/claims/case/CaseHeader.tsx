/**
 * The head of a case (11.1, 1): customer, claim and merged reports, then the case's status as a wide banner with what
 * it means (Max, 7 Dec: the status is the first thing to see), then car and policy with the link chip (its evidence
 * on hover), the coverage line with German terms explained, the next open deadline and what has been done so far.
 */
import { Tooltip } from 'radix-ui';
import type { WorkItem } from '../../../domain/types';
import type { RowInfo } from '../useClaimsList';
import type { ItemStateName } from '../../../domain/workspace';
import { countdown, formatDue, formatDueShort } from '../../../domain/time';
import { linkLabel, STATUS_ICON } from '../format';
import { ROW_STATUS_LABELS, type RowStatus } from '../../../domain/caseState';
import { WithTerms } from '../../../components/WithTerms';
import { deadlineName } from '../../../copy/deadlines';
import styles from './CaseHeader.module.css';

/** What Lena has done on the case, in her words ("open" means nothing has been recorded yet). */
const WORK_STATUS: Record<ItemStateName, string> = {
  open: 'Nothing yet',
  handled: 'Handled',
  handed_over: 'Handed over',
  on_hold: 'On hold',
  closed: 'Closed',
};

/** The sentence that leads into the reasons of a status. */
const STATUS_LEAD: Record<RowStatus, string> = {
  needs_you: 'Before the reply can go out:',
  ready: 'The reply is checked and ready to send.',
  blocked: "The reply can't go out as it is:",
  done: 'Done for today: your actions are recorded in Activity.',
};

/**
 * The status of the case as a wide banner: icon and word, then why, from the same function as the list's status
 * (reply.ts replyNeeds). The status word is about the reply; how many required actions are still open is said under
 * it, so "Ready" never hides a Dekra request still to send. The actions themselves stand once, in the card that
 * follows (I31).
 */
function StatusBanner({ status, reasons, openRequired }: { status: RowStatus; reasons: string[]; openRequired: number }) {
  const Icon = STATUS_ICON[status];
  return (
    <div className={`${styles.banner} ${styles[status]}`} role="status">
      <p className={styles.bannerWord}>
        <Icon size={22} strokeWidth={2} aria-hidden="true" />
        {ROW_STATUS_LABELS[status]}
      </p>
      <p className={styles.bannerText}>{STATUS_LEAD[status]}</p>
      {status !== 'done' && reasons.length > 0 && (
        <ul className={styles.bannerList}>
          {reasons.map((r) => (
            <li key={r}>
              <WithTerms text={r} />
            </li>
          ))}
        </ul>
      )}
      {status !== 'done' && openRequired > 0 && (
        <p className={styles.bannerAlso}>
          {openRequired === 1 ? 'First the required action below.' : `First the ${openRequired} required actions below.`}
        </p>
      )}
    </div>
  );
}

interface CaseHeaderProps {
  it: WorkItem;
  row: RowInfo;
  workStatus: ItemStateName;
  now: number;
  nextKind: string | null;
  /** Why the case has its status (reply.ts replyNeeds, plus "taken out of the batch"). */
  reasons: string[];
  /** How many required actions are not done yet (caseButtons.ts requiredActions). */
  openRequired: number;
  /** The case's steps (required actions and the reply) done so far, of all of them. */
  progress: { done: number; total: number };
}

export function CaseHeader({ it, row, workStatus, now, nextKind, reasons, openRequired, progress }: CaseHeaderProps) {
  // While the case is under way, how many of its steps are done; then what the work came to.
  const underWay = workStatus !== 'closed' && workStatus !== 'on_hold' && progress.done > 0 && progress.done < progress.total;
  const match = it.policy_matches[it.master_claim_id];
  const link = linkLabel(it);
  const pol = it.policy;
  const due = row.nextDue;
  return (
    <header className={styles.header}>
      <div className={styles.top}>
        <h2 id="case-title" className={styles.name}>
          {it.customer.title ? `${it.customer.title} ` : ''}
          {it.customer.name}
        </h2>
      </div>
      <p className={styles.ids}>
        <span className="tabular">{it.id}</span>
        {it.duplicate_claim_ids.length > 0 && (
          <span title={it.duplicate_reason ?? undefined}>
            {' '}
            + {it.duplicate_claim_ids.join(', ')} merged (reported {it.claim_ids.length}×)
          </span>
        )}
        {it.split_note && <span className={styles.note}> {it.split_note}</span>}
      </p>
      <StatusBanner status={row.status} reasons={reasons} openRequired={openRequired} />
      <dl className={styles.facts}>
        <div>
          <dt>Car</dt>
          <dd>{pol ? `${pol.vehicle}, ${pol.plate}` : 'No policy linked'}</dd>
        </div>
        <div>
          <dt>Policy</dt>
          <dd>
            {pol?.policy_id ?? '–'}{' '}
            <Tooltip.Root>
              <Tooltip.Trigger asChild>
                <span tabIndex={0} className={`${styles.chip} ${link.tone === 'attention' ? styles.attention : ''}`}>
                  {match?.method === 'export' ? 'From the export' : match?.method === 'matched' ? `Linked by the tool, ${match.confidence} confidence` : 'Not found'}
                </span>
              </Tooltip.Trigger>
              <Tooltip.Portal>
                <Tooltip.Content className={styles.tip} sideOffset={6} collisionPadding={16}>
                  {match?.points.length ? (
                    <ul>
                      {match.points.map((p) => (
                        <li key={p.identifier}>
                          {p.identifier}: {p.on_claim} {p.on_policy && p.on_policy !== p.on_claim ? `vs ${p.on_policy}` : ''} ({p.points > 0 ? '+' : ''}
                          {p.points})
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <span>{match?.method === 'export' ? 'The claim names its policy in the export.' : 'No identifier matched a policy.'}</span>
                  )}
                  {match?.rule && <span className={styles.rule}>{match.rule}</span>}
                </Tooltip.Content>
              </Tooltip.Portal>
            </Tooltip.Root>
          </dd>
        </div>
        <div>
          <dt>Cover</dt>
          <dd>
            <WithTerms text={it.coverage_line} />
          </dd>
        </div>
        <div>
          <dt>Next deadline</dt>
          <dd className={due !== null && due < now ? styles.overdue : undefined}>
            {due === null ? (
              'None open'
            ) : (
              <>
                {nextKind ? `${deadlineName(nextKind)}, ` : ''}
                <span className="tabular" title={formatDue(due, now)}>
                  {formatDueShort(due, now)} ({countdown(due, now)})
                </span>
              </>
            )}
          </dd>
        </div>
        <div>
          <dt>What has been done</dt>
          <dd>
            {underWay ? `${progress.done} of ${progress.total} steps done` : WORK_STATUS[workStatus]}
            {row.hold && row.hold.holdUntil !== null && ` until ${formatDueShort(row.hold.holdUntil, now)}: ${row.hold.reason ?? ''}`}
          </dd>
        </div>
      </dl>
    </header>
  );
}
