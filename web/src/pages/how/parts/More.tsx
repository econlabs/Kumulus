/**
 * Part 13, the details (SPEC 16.2–16.5): how every record is joined, the plausibility checks, the handbook check per
 * claim and the raw data, each on a page of its own.
 */
import { Link } from 'react-router';
import { useData } from '../../../data/context';
import styles from './parts.module.css';

export function More() {
  const { data } = useData();
  const j = data.summary.joins as { open?: number; needs_confirmation?: number };
  const conflicts = data.summary.consistency.reduce((n, c) => n + c.conflict, 0);
  const applies = Object.values(data.summary.handbook_checks).reduce((n, c) => n + c.applies, 0);
  const rows = Object.values(data.meta.imports?.at(-1)?.rows ?? {}).reduce((n, r) => n + r.inserted, 0);
  return (
    <ul className={styles.list}>
      <li>
        <Link to="/how/joins">Joins</Link>: every claim to its policy with the points behind the link, the replies to the
        noreply address, the merged second reports and the calls. Open now: {j.open ?? 0}; to confirm: {j.needs_confirmation ?? 0}.
      </li>
      <li>
        <Link to="/how/checks">Plausibility checks</Link>: sources that describe the same fact, compared on every run. Conflicts
        now: {conflicts}, each shown on its case.
      </li>
      <li>
        <Link to="/how/handbook">Handbook check per claim</Link>: every rule against every work item, {applies} rule checks that
        apply.
      </li>
      <li>
        <Link to="/how/data/claims">Raw data</Link>: the {rows} rows of the export as they were imported into kumulus.db, with
        the deadlines the tool found.
      </li>
    </ul>
  );
}
