/**
 * Joins (SPEC 16.2, P12): how every record is connected, from the run that built the app. Policy links with the points
 * behind each one, the replies to the noreply address, the merged second reports, and the calls against their claims.
 */
import { useMemo, useState } from 'react';
import { Link } from 'react-router';
import { useData } from '../../../data/context';
import type { JoinStatus } from '../../../domain/types';
import styles from './pages.module.css';

/** The chip of a join's status. */
function Status({ status }: { status: JoinStatus }) {
  const cls = status === 'confirmed' ? styles.good : status === 'open' ? styles.critical : styles.attention;
  return <span className={`${styles.chip} ${cls}`}>{status}</span>;
}

export function JoinsPage() {
  const { data } = useData();
  const j = data.joins;
  const [onlyTool, setOnlyTool] = useState(true);
  const [q, setQ] = useState('');
  const caseOf = (claimId: string) => data.claims[claimId]?.work_item_id ?? claimId;
  const links = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return j.policy_links.filter(
      (l) => (!onlyTool || l.method !== 'export') && (!needle || `${l.from} ${l.to ?? ''} ${l.points_text} ${l.notes.join(' ')}`.toLowerCase().includes(needle)),
    );
  }, [j.policy_links, onlyTool, q]);
  const byTool = j.policy_links.filter((l) => l.method !== 'export');
  const channels = byTool.reduce<Record<string, number>>((m, l) => ((m[l.channel] = (m[l.channel] ?? 0) + 1), m), {});
  const merged = new Set(j.merges.flatMap((m) => [m.from, m.to]));
  return (
    <article className={styles.page}>
      <h1 className={styles.title}>Joins</h1>
      <p className={styles.lead}>
        How every record is connected, from the run that built this site. {byTool.length} claims came without a policy (
        {Object.entries(channels).map(([c, n]) => `${n} ${c}`).join(', ')}); the tool linked each of them, and{' '}
        {byTool.filter((l) => merged.has(l.from)).length} of them turned out to be one of the {j.merges.length} second reports of a
        damage already in the queue. A link found by one identifier only waits for Lena's confirmation (D-11).
      </p>

      <section className={styles.section} aria-labelledby="joins-policy">
        <h2 id="joins-policy">Policy links</h2>
        <div className={styles.bar}>
          <label>
            <input type="checkbox" checked={onlyTool} onChange={(e) => setOnlyTool(e.target.checked)} /> Only the {byTool.length} the tool made
            (of {j.policy_links.length})
          </label>
          <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Claim, policy, identifier" aria-label="Search the policy links" />
          <span className={styles.small}>{links.length} shown</span>
        </div>
        <div className={styles.wrap} style={{ maxHeight: 520 }}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th>Claim</th>
                <th>Channel</th>
                <th>Policy</th>
                <th>How</th>
                <th>Points</th>
                <th>Runner-up</th>
                <th>Notes</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {links.map((l) => (
                <tr key={l.from}>
                  <td>
                    <Link to={`/claims/${caseOf(l.from)}`}>{l.from}</Link>
                  </td>
                  <td>{l.channel}</td>
                  <td>{l.to ?? '–'}</td>
                  <td>
                    <span className={`${styles.chip} ${l.method !== 'export' && l.confidence !== 'high' ? styles.attention : ''}`}>
                      {l.method === 'export' ? 'Export' : `Tool, ${l.confidence} ${l.score}`}
                    </span>
                  </td>
                  <td>{l.points_text}</td>
                  <td>{l.runner_up ? `${l.runner_up.policy_id} (${l.runner_up.score})` : '–'}</td>
                  <td>{l.notes.join('; ')}</td>
                  <td>
                    <Status status={l.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className={styles.section} aria-labelledby="joins-messages">
        <h2 id="joins-messages">Replies to the noreply address</h2>
        <div className={styles.wrap}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th>Message</th>
                <th>Sent</th>
                <th>Sender</th>
                <th>Linked claim</th>
                <th>Methods</th>
                <th>Agree</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {j.message_links.map((m) => (
                <tr key={m.from}>
                  <td>{m.from}</td>
                  <td>{m.sent_at.replace('T', ' ')}</td>
                  <td>{m.sender}</td>
                  <td>{m.to ? <Link to={`/claims/${caseOf(m.to)}`}>{m.to}</Link> : '–'}</td>
                  <td>{m.methods.map((x) => `${x.method}: ${x.claim_id ?? '–'}`).join('; ')}</td>
                  <td>{m.methods_agree === null ? '–' : m.methods_agree ? 'yes' : 'no'}</td>
                  <td>
                    <Status status={m.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className={styles.section} aria-labelledby="joins-merges">
        <h2 id="joins-merges">Second reports merged into the older claim (R4)</h2>
        <div className={styles.wrap} style={{ maxHeight: 420 }}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th>Kept claim</th>
                <th>Reported</th>
                <th>Merged claim</th>
                <th>Reported</th>
                <th>Policy</th>
                <th>Event date</th>
                <th>Why</th>
              </tr>
            </thead>
            <tbody>
              {j.merges.map((m) => (
                <tr key={m.from}>
                  <td>
                    <Link to={`/claims/${caseOf(m.to)}`}>{m.to}</Link>
                  </td>
                  <td>
                    {m.kept_channel}, {m.kept_opened_at.replace('T', ' ')}
                  </td>
                  <td>{m.from}</td>
                  <td>
                    {m.merged_channel}, {m.merged_opened_at.replace('T', ' ')}
                  </td>
                  <td>{m.policy_id}</td>
                  <td>{m.event_date}</td>
                  <td>{m.why_kept}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className={styles.section} aria-labelledby="joins-calls">
        <h2 id="joins-calls">Calls against their claims</h2>
        <p className={styles.lead}>What the voice agent captured, field by field, against the claim it opened.</p>
        <div className={styles.wrap} style={{ maxHeight: 420 }}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th>Call</th>
                <th>Claim</th>
                {(['name', 'plate', 'phone', 'damage', 'policy_no', 'location'] as const).map((f) => (
                  <th key={f}>{f.replace('_no', ' number')}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {j.call_links.map((c) => (
                <tr key={c.from}>
                  <td>{c.from}</td>
                  <td>{c.to ? <Link to={`/claims/${caseOf(c.to)}`}>{c.to}</Link> : '–'}</td>
                  {(['name', 'plate', 'phone', 'damage', 'policy_no', 'location'] as const).map((f) => (
                    <td key={f} className={c.checks[f] === 'equal' ? undefined : styles.muted}>
                      {c.checks[f]}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </article>
  );
}
