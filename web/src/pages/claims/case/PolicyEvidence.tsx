/**
 * Policy, linking and documents (11.1, 6): the policy's fields, how the tool linked each claim (points per
 * identifier, score, confidence, the runner-up, a misheard plate), and the documents by type. Evidence, so it folds
 * like the others (I31); folded it names the policy, how it was linked and how many files came. A link to confirm
 * names its evidence in the required actions already.
 */
import type { WorkItem } from '../../../domain/types';
import { WithTerms } from '../../../components/WithTerms';
import { Fold } from './Fold';
import styles from './PolicyEvidence.module.css';

export function PolicyEvidence({ it }: { it: WorkItem }) {
  const master = it.policy_matches[it.master_claim_id];
  const pol = it.policy;
  const docs = it.signals.docs;
  const attachments = it.timeline.flatMap((e) => (e.kind === 'message' ? e.attachments.map((a) => ({ ...a, at: e.at })) : []));
  const summary = [
    pol?.policy_id ?? 'No policy',
    master?.method === 'export' ? 'from the export' : master?.method === 'matched' ? `linked by the tool, ${master.confidence}` : null,
    `${attachments.length} file${attachments.length === 1 ? '' : 's'}`,
  ].filter(Boolean).join(' · ');
  return (
    <Fold id="policy" title="Policy, linking and documents" summary={summary}>
      {pol ? (
        <dl className={styles.fields}>
          <dt>Holder</dt>
          <dd>
            {pol.holder_title} {pol.holder_name}
          </dd>
          <dt>Car</dt>
          <dd>
            {pol.vehicle} ({pol.vehicle_year}), {pol.plate}
          </dd>
          <dt>Cover</dt>
          <dd>
            <WithTerms text={`${pol.coverage}; deductible Teilkasko €${pol.deductible_teilkasko_eur}, Vollkasko €${pol.deductible_vollkasko_eur}; mobility cover ${pol.mobility_cover}`} />
          </dd>
          <dt>Contact</dt>
          <dd>
            {pol.holder_email}, {pol.holder_phone}
          </dd>
        </dl>
      ) : (
        <p className={styles.none}>No policy linked.</p>
      )}
      {Object.entries(it.policy_matches).map(([claimId, m]) => (
        <div key={claimId} className={styles.match}>
          <p className={styles.sub}>
            {claimId}: {m.method === 'export' ? 'policy named in the export' : m.method === 'matched' ? `linked by the tool, ${m.confidence} confidence, score ${m.score}` : 'no policy found'}
          </p>
          {m.points.length > 0 && (
            <table className={`${styles.points} tabular`}>
              <thead>
                <tr>
                  <th scope="col">Identifier</th>
                  <th scope="col">On the claim</th>
                  <th scope="col">On the policy</th>
                  <th scope="col">Points</th>
                </tr>
              </thead>
              <tbody>
                {m.points.map((p) => (
                  <tr key={p.identifier}>
                    <td>{p.identifier}</td>
                    <td>{p.on_claim}</td>
                    <td>{p.on_policy ?? '–'}</td>
                    <td>
                      {p.points > 0 ? '+' : ''}
                      {p.points} {p.note && <span className={styles.note}>{p.note}</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {m.rule && <p className={styles.note}>{m.rule}</p>}
          {m.runner_up && <p className={styles.note}>Runner-up: {m.runner_up.policy_id}, score {m.runner_up.score}</p>}
          {m.plate_discrepancy && (
            <p className={styles.note}>
              Plate reported {m.plate_discrepancy.reported}, on the policy {m.plate_discrepancy.policy}
            </p>
          )}
        </div>
      ))}
      <div className={styles.docs}>
        <p className={styles.sub}>Documents</p>
        <p className={styles.note}>
          Photos {docs.photos}
          {docs.assessor_report && <>, <WithTerms text={`Gutachten ${docs.assessor_report}`} /></>}
          {docs.cost_estimate && <>, <WithTerms text={`KVA ${docs.cost_estimate}`} /></>}
          {docs.invoice && <>, <WithTerms text={`Rechnung ${docs.invoice}`} /></>}
          {docs.police_report && <>, <WithTerms text={`Anzeige ${docs.police_report}`} /></>}
          {docs.sketch && <>, <WithTerms text={`Unfallskizze ${docs.sketch}`} /></>}
          {docs.game_certificate && <>, <WithTerms text={`Wildunfallbescheinigung ${docs.game_certificate}`} /></>}
        </p>
        {attachments.length > 0 && (
          <ul className={styles.files}>
            {attachments.map((a) => (
              <li key={`${a.name}-${a.at}`}>
                {a.name} ({a.type}, {a.size_kb} KB)
              </li>
            ))}
          </ul>
        )}
      </div>
    </Fold>
  );
}
