/**
 * The head of a case (11.1, 1): customer, claim and merged reports, car and policy with the link chip (its evidence
 * on hover), the coverage line with German terms explained, the next open deadline and the work status.
 */
import { Tooltip } from 'radix-ui';
import type { WorkItem } from '../../../domain/types';
import type { RowInfo } from '../useClaimsList';
import type { ItemStateName } from '../../../domain/workspace';
import { countdown, formatDue, formatDueShort } from '../../../domain/time';
import { linkLabel, StatusLabel } from '../format';
import { WithTerms } from '../../../components/WithTerms';
import { deadlineName } from '../../../copy/deadlines';
import styles from './CaseHeader.module.css';

const WORK_STATUS: Record<ItemStateName, string> = {
  open: 'Open',
  handled: 'Handled',
  handed_over: 'Handed over',
  on_hold: 'On hold',
  closed: 'Closed',
};

interface CaseHeaderProps {
  it: WorkItem;
  row: RowInfo;
  workStatus: ItemStateName;
  now: number;
  nextKind: string | null;
}

export function CaseHeader({ it, row, workStatus, now, nextKind }: CaseHeaderProps) {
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
        <StatusLabel status={row.status} />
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
          <dt>Work status</dt>
          <dd>
            {WORK_STATUS[workStatus]}
            {row.hold && row.hold.holdUntil !== null && ` until ${formatDueShort(row.hold.holdUntil, now)}: ${row.hold.reason ?? ''}`}
          </dd>
        </div>
      </dl>
    </header>
  );
}
