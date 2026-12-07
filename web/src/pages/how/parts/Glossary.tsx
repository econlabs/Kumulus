/** Part 12, the German terms (P7, G2): the handbook glossary, as every tooltip in the app shows it. */
import { useData } from '../../../data/context';
import styles from './parts.module.css';

export function Glossary() {
  const { glossary } = useData();
  const terms = [...glossary].map(([term, t]) => ({ term, ...t })).sort((a, b) => a.term.localeCompare(b.term, 'de'));
  return (
    <table className={styles.table}>
      <thead>
        <tr>
          <th>Term</th>
          <th>Meaning</th>
          <th>Source</th>
        </tr>
      </thead>
      <tbody>
        {terms.map((t) => (
          <tr key={t.term}>
            <td lang="de">
              <strong>{t.term}</strong>
            </td>
            <td>{t.meaning}</td>
            <td className={styles.muted}>{t.source}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
