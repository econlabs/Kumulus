/**
 * Part 8, evidence (SPEC 16.1): the queue clean-up, the checks against Lena's own decisions as a 2 × 2 table, and the
 * three charts that moved here from the Overview (I7): the storm's intake per hour, where the claims go, and why the
 * AI drafts are blocked. Each chart can be read as a table.
 */
import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router';
import { useData } from '../../../data/context';
import { Chart, type ChartClick } from '../../../charts/Chart';
import { chartTokens } from '../../../charts/tokens';
import { TableToggle } from '../../../components/TableToggle';
import { draftFlagRanking, INTAKE_CHANNELS, intakePerHour, queueFlow } from '../../../domain/evidence';
import { formatTime } from '../../../domain/time';
import { flagName } from '../../../copy/flags';
import { flagsOption, flowOption, intakeOption, INTAKE_NAMES } from '../charts/options';
import styles from './parts.module.css';

export function Evidence() {
  const { data } = useData();
  const q = data.summary.queue;
  const lb = data.summary.lena_baseline;
  const L = lb.checker_vs_lena;
  return (
    <>
      <p className={styles.text}>
        <strong>The queue clean-up before 08:00.</strong> {q.claims} claims became {q.work_items} work items:{' '}
        {q.duplicate_claims_merged} second reports merged into the older claim, {q.policies_linked_by_tool} policies linked by the
        tool ({Object.entries(q.policy_link_confidence).map(([k, v]) => `${v} ${k}`).join(', ')} confidence), {q.plate_corrections}{' '}
        plates misheard by the voice agent corrected, {q.orphan_messages_linked} replies to the noreply address linked to their
        claims.
      </p>
      <p className={styles.text}>
        <strong>The checks against Lena's own decisions.</strong> Before the storm Lena handled {lb.handled_drafts} AI drafts:
        she sent {lb.status_counts.sent_unchanged ?? 0} unchanged, edited {lb.status_counts.edited ?? 0} and discarded{' '}
        {lb.status_counts.discarded ?? 0}. The checks agree with her on {L.flagged_and_changed + L.not_flagged_and_unchanged} of{' '}
        {lb.handled_drafts}.
      </p>
      <table className={styles.table} style={{ maxWidth: 620 }}>
        <thead>
          <tr>
            <th>
              <span className="visually-hidden">The checks</span>
            </th>
            <th className={styles.num}>Lena edited or discarded</th>
            <th className={styles.num}>Lena sent unchanged</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th>The checks raise a flag</th>
            <td className={styles.num}>{L.flagged_and_changed}</td>
            <td className={styles.num}>{L.flagged_but_sent_unchanged}</td>
          </tr>
          <tr>
            <th>The checks find nothing</th>
            <td className={styles.num}>{L.not_flagged_but_changed}</td>
            <td className={styles.num}>{L.not_flagged_and_unchanged}</td>
          </tr>
        </tbody>
      </table>
      <ul className={styles.list}>
        <li>
          What her edits removed: {Object.entries(lb.flags_removed_by_lena_edits).map(([f, n]) => `${flagName(f, data.rules.checks)} ${n}`).join(', ')}.
        </li>
        <li>
          Why she discarded drafts: {Object.entries(lb.flags_on_discarded_drafts).map(([f, n]) => `${flagName(f, data.rules.checks)} ${n}`).join(', ')}.
        </li>
        <li>
          What she sent unchanged: {Object.entries(lb.categories_sent_unchanged).map(([c, n]) => `${c.replaceAll('_', ' ')} ${n}`).join(', ')}. This is the
          basis of the autonomy policy.
        </li>
      </ul>
      <IntakeChart />
      <FlowChart />
      <FlagsChart />
    </>
  );
}

/** Chart b: the storm's intake per hour and channel. */
function IntakeChart() {
  const { data } = useData();
  const [asTable, setAsTable] = useState(false);
  const b = useMemo(() => intakePerHour(data), [data]);
  const option = useMemo(() => intakeOption(b, chartTokens()), [b]);
  const peak = b.hours.reduce((best, h, i) => {
    const n = INTAKE_CHANNELS.reduce((s, c) => s + b.byChannel[c][i]!, 0);
    return n > best.n ? { h, n } : best;
  }, { h: b.hours[0] ?? 0, n: -1 });
  return (
    <figure className={styles.figure}>
      <figcaption>
        b. Storm intake per hour: {b.total} claims, most at {formatTime(peak.h)} ({peak.n}){' '}
        <TableToggle asTable={asTable} onToggle={() => setAsTable(!asTable)} />
      </figcaption>
      {asTable ? (
        <table className={styles.table}>
          <thead>
            <tr>
              <th>Hour</th>
              {INTAKE_CHANNELS.map((c) => (
                <th key={c} className={styles.num}>
                  {INTAKE_NAMES[c]}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {b.hours.map((h, i) => (
              <tr key={h}>
                <td>{formatTime(h)}</td>
                {INTAKE_CHANNELS.map((c) => (
                  <td key={c} className={styles.num}>
                    {b.byChannel[c][i]}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <Chart option={option} height={260} title={`Storm claims per hour and channel: ${INTAKE_CHANNELS.map((c) => `${INTAKE_NAMES[c]} ${b.totals[c]}`).join(', ')}`} />
      )}
      <p>
        By channel: {INTAKE_CHANNELS.map((c) => `${INTAKE_NAMES[c]} ${b.totals[c]}`).join(', ')}. R7 makes the same wave fall due one
        working day later, which is why the evening is the busy time for first replies.
      </p>
    </figure>
  );
}

/** Chart c: where the claims go; a click on a step opens Claims filtered to it. */
function FlowChart() {
  const { data, plan } = useData();
  const navigate = useNavigate();
  const [asTable, setAsTable] = useState(false);
  const c = useMemo(() => queueFlow(data, plan), [data, plan]);
  const option = useMemo(() => flowOption(c, chartTokens()), [c]);
  const onClick = (e: ChartClick) => {
    const node = c.nodes.find((n) => n.id === (e.data as { name?: string })?.name);
    if (node?.step) navigate(`/claims?step=${node.step}`);
  };
  return (
    <figure className={styles.figure}>
      <figcaption>
        c. Where the claims go, as the pipeline placed them at {formatTime(Date.parse(`${data.meta.snapshot_at}Z`) / 60_000)}{' '}
        <TableToggle asTable={asTable} onToggle={() => setAsTable(!asTable)} />
      </figcaption>
      {asTable ? (
        <table className={styles.table}>
          <thead>
            <tr>
              <th>From</th>
              <th>To</th>
              <th className={styles.num}>Count</th>
            </tr>
          </thead>
          <tbody>
            {c.links.map((l) => (
              <tr key={`${l.source}-${l.target}`}>
                <td>{c.nodes.find((n) => n.id === l.source)?.label}</td>
                <td>{c.nodes.find((n) => n.id === l.target)?.label}</td>
                <td className={styles.num}>{l.value}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <Chart option={option} height={380} title="Claims to work items to the steps of the work plan" onClick={onClick} />
      )}
      <p>A click on a step opens the Claims list filtered to it.</p>
    </figure>
  );
}

/** Chart d: why the AI drafts are blocked; a click on a bar opens the cases whose draft raises that flag. */
function FlagsChart() {
  const { data } = useData();
  const navigate = useNavigate();
  const [asTable, setAsTable] = useState(false);
  const d = useMemo(() => draftFlagRanking(data, 10), [data]);
  const option = useMemo(() => flagsOption(d.bars, d.other, (id) => flagName(id, data.rules.checks), chartTokens()), [d, data]);
  const onClick = (e: ChartClick) => {
    const id = (e.data as { flagId?: string })?.flagId;
    if (id && id !== 'other') navigate(`/claims?flag=${id}`);
  };
  return (
    <figure className={styles.figure}>
      <figcaption>
        d. Why the {d.drafts} pending AI drafts are blocked: the flags most often raised{' '}
        <TableToggle asTable={asTable} onToggle={() => setAsTable(!asTable)} />
      </figcaption>
      {asTable ? (
        <table className={styles.table}>
          <thead>
            <tr>
              <th>Flag</th>
              <th>Rule</th>
              <th className={styles.num}>Drafts</th>
            </tr>
          </thead>
          <tbody>
            {d.bars.map((b) => (
              <tr key={b.id}>
                <td>{flagName(b.id, data.rules.checks)}</td>
                <td>{b.rule}</td>
                <td className={styles.num}>{b.count}</td>
              </tr>
            ))}
            {d.other > 0 && (
              <tr>
                <td>Other</td>
                <td />
                <td className={styles.num}>{d.other}</td>
              </tr>
            )}
          </tbody>
        </table>
      ) : (
        <Chart option={option} height={(d.bars.length + 1) * 26 + 8} title="Flags raised on the pending AI drafts, most first" onClick={onClick} />
      )}
      <p>A draft can raise several flags. A click on a bar opens the cases whose draft raises it.</p>
    </figure>
  );
}
