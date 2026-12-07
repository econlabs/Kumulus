/**
 * Handbook check per claim (SPEC 16.4, P15): first all facts of a damage event are collected with their source, then
 * each handbook rule is judged against them. The totals per rule, and per rule every case where a draft breaks it
 * (violation) or Lena has something to do (action).
 */
import { useMemo, useState } from 'react';
import { Link } from 'react-router';
import { useData } from '../../../data/context';
import type { RuleId } from '../../../domain/types';
import styles from './pages.module.css';

const ORDER: RuleId[] = ['COVER', 'DEDUCTIBLE', 'ITEMS', 'MOB', 'R1', 'R2', 'R3', 'R4', 'R5', 'R6', 'R7'];

export function HandbookPage() {
  const { data } = useData();
  const totals = data.summary.handbook_checks;
  const [rule, setRule] = useState<RuleId>('R1');
  const cases = useMemo(
    () =>
      data.work_items
        .map((it) => ({ it, c: it.rule_checks.find((r) => r.rule === rule) }))
        .filter((x): x is { it: (typeof data.work_items)[number]; c: NonNullable<typeof x.c> } => Boolean(x.c && (x.c.status === 'violation' || x.c.status === 'action'))),
    [data, rule],
  );
  return (
    <article className={styles.page}>
      <h1 className={styles.title}>Handbook check per claim</h1>
      <p className={styles.lead}>
        Collect, then judge: all sheets are read and joined, every fact of a damage event is collected with its source, and
        only then is each handbook rule evaluated. A <em>violation</em> is a pending AI draft that breaks the rule; an{' '}
        <em>action</em> is something Lena has to do.
      </p>
      <div className={styles.wrap}>
        <table className={styles.table}>
          <thead>
            <tr>
              <th>Rule</th>
              <th className={styles.num}>Applies</th>
              <th className={styles.num}>Violation</th>
              <th className={styles.num}>Action</th>
              <th className={styles.num}>OK</th>
              <th className={styles.num}>Not applicable</th>
            </tr>
          </thead>
          <tbody>
            {ORDER.map((id) => {
              const t = totals[id];
              if (!t) return null;
              return (
                <tr key={id} aria-selected={rule === id}>
                  <td>
                    <button type="button" onClick={() => setRule(id)} style={{ all: 'unset', cursor: 'pointer', fontWeight: rule === id ? 700 : 500, textDecoration: 'underline' }}>
                      {t.title}
                    </button>
                  </td>
                  <td className={styles.num}>{t.applies}</td>
                  <td className={styles.num}>{t.violation}</td>
                  <td className={styles.num}>{t.action}</td>
                  <td className={styles.num}>{t.ok}</td>
                  <td className={styles.num}>{t.not_applicable}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <section className={styles.section} aria-labelledby="hb-cases">
        <h2 id="hb-cases">
          {totals[rule]?.title}: {cases.length} {cases.length === 1 ? 'case' : 'cases'} with a violation or an action
        </h2>
        <div className={styles.wrap} style={{ maxHeight: 560 }}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th>Case</th>
                <th>Status</th>
                <th>Why</th>
                <th>Evidence</th>
                <th>Source</th>
              </tr>
            </thead>
            <tbody>
              {cases.map(({ it, c }) => (
                <tr key={it.id}>
                  <td>
                    <Link to={`/claims/${it.id}`}>{it.customer.name}</Link>
                    <div className={styles.small}>{it.id}</div>
                  </td>
                  <td>
                    <span className={`${styles.chip} ${c.status === 'violation' ? styles.critical : styles.attention}`}>{c.status}</span>
                  </td>
                  <td>{c.why}</td>
                  <td>{c.evidence ? <q>{c.evidence}</q> : '–'}</td>
                  <td className={styles.small}>{c.source ?? '–'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </article>
  );
}
