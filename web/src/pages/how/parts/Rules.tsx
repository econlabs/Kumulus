/**
 * Part 5, the rules (SPEC 16.1, 16.4): the handbook's covers, R1–R7 and mobility, each with the checks that enforce it
 * on every outgoing text and what the handbook check per claim found in this run.
 */
import { useMemo } from 'react';
import { Link } from 'react-router';
import { useData } from '../../../data/context';
import { flagName } from '../../../copy/flags';
import { WithTerms } from '../../../components/WithTerms';
import type { RuleId } from '../../../domain/types';
import styles from './parts.module.css';

/** The rule each part of the handbook check is listed under (16.4), in the handbook's order. */
const ORDER: RuleId[] = ['COVER', 'DEDUCTIBLE', 'ITEMS', 'MOB', 'R1', 'R2', 'R3', 'R4', 'R5', 'R6', 'R7'];

export function Rules() {
  const { data } = useData();
  const hb = data.rules.handbook as { covers: Record<string, string>; rules: Record<string, string> };
  const checks = data.summary.handbook_checks;
  // Which checks enforce which rule: the rule every flag in the data names.
  const flagsByRule = useMemo(() => {
    const m = new Map<string, Set<string>>();
    for (const it of data.work_items)
      for (const f of [...it.ai_drafts.flatMap((d) => d.flags), ...it.suggested_messages.flatMap((s) => s.check?.flags ?? [])])
        m.set(f.rule, (m.get(f.rule) ?? new Set()).add(f.id));
    return m;
  }, [data]);
  const text = (id: RuleId) =>
    id === 'COVER' ? Object.entries(hb.covers).filter(([k]) => ['Haftpflicht', 'Teilkasko', 'Vollkasko'].includes(k)).map(([k, v]) => `${k}: ${v}`).join(' ')
    : id === 'DEDUCTIBLE' ? hb.covers.Deductible
    : id === 'ITEMS' ? 'Items inside the car are not covered (Hausratversicherung).'
    : id === 'MOB' ? (hb.covers.Mobility ?? hb.rules.MOB)
    : hb.rules[id];
  return (
    <>
      <p className={styles.text}>
        The handbook's rules as the tool applies them. Each line says what the rule asks, which checks enforce it on every
        outgoing text, and what the handbook check found over the {data.work_items.length} work items (a <em>violation</em> is
        a pending AI draft that breaks the rule; an <em>action</em> is something Lena has to do).
      </p>
      <table className={styles.table}>
        <thead>
          <tr>
            <th>Rule</th>
            <th>What it asks</th>
            <th>Checks on every text</th>
            <th className={styles.num}>Applies</th>
            <th className={styles.num}>Violation</th>
            <th className={styles.num}>Action</th>
          </tr>
        </thead>
        <tbody>
          {ORDER.map((id) => {
            const c = checks[id];
            const ids = [...(flagsByRule.get(id === 'COVER' || id === 'DEDUCTIBLE' ? 'R1' : id) ?? [])];
            return (
              <tr key={id}>
                <td>
                  <strong>{c?.title ?? id}</strong>
                </td>
                <td>
                  <WithTerms text={text(id) ?? ''} />
                </td>
                <td>{id === 'COVER' || id === 'DEDUCTIBLE' ? 'see R1' : ids.length ? ids.map((f) => flagName(f, data.rules.checks)).join('; ') : '–'}</td>
                <td className={styles.num}>{c?.applies ?? '–'}</td>
                <td className={styles.num}>{c?.violation ?? '–'}</td>
                <td className={styles.num}>{c?.action ?? '–'}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className={styles.note}>
        Per claim, the case view shows the same check as a list ("Handbook rules"). All of it, rule by rule and case by case,
        is on <Link to="/how/handbook">Handbook check per claim</Link>.
      </p>
    </>
  );
}
