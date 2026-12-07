/**
 * Part 6, the AI reading of the inbound texts (SPEC P17, I15): what the reading is, how Python checks it, how it is
 * combined with the rules, and where the two agree. An unread text never goes out in the batch.
 */
import { useData } from '../../../data/context';
import styles from './parts.module.css';

/** Plain names of the reading's parameters; questions are named by their question type. */
function paramName(param: string, labels: Record<string, string>): string {
  if (param.startsWith('question:')) return `Question: ${labels[param.slice(9)] ?? param.slice(9).replaceAll('_', ' ')}`;
  const words = param.replaceAll('_', ' ');
  return words.charAt(0).toUpperCase() + words.slice(1);
}

export function Reading() {
  const { data } = useData();
  const r = data.summary.reading;
  if (!r) return <p className={styles.text}>This run used the rules only; no AI reading was loaded.</p>;
  const labels = Object.fromEntries(data.rules.intents.map((i) => [i.id, i.label]));
  const rows = Object.entries(r.comparison ?? {}).sort((a, b) => b[1].both + b[1].rules_only + b[1].ai_only - (a[1].both + a[1].rules_only + a[1].ai_only));
  const reader = r.readers[0];
  return (
    <>
      <p className={styles.text}>
        Every inbound text (customers, workshops, lawyers, the assessor, call transcripts) was read once by a language model
        against a fixed list of things to look for: broken glass, water, injury, questions, deadlines, amounts and more,
        each with the quote it rests on. {reader?.model ? `The reading was done with ${reader.model}` : 'The reading was done'}
        {reader?.read_at ? ` on ${reader.read_at}` : ''}, written to a file and committed; the app and the build never call a model.
      </p>
      <ul className={styles.list}>
        <li>
          <strong>Checked by Python:</strong> {r.valid} of {r.texts} readings are valid (the quote is in the text, the values
          are allowed). {r.issues.length ? `${r.issues.length} issues.` : 'No issues.'}
        </li>
        <li>
          <strong>Combined with the rules:</strong> where the reading and the phrase lists disagree, the item gets the stricter
          reading, and the disagreement is shown in the case.
        </li>
        <li>
          <strong>Never unread in the batch:</strong> a text without a valid reading keeps its case out of the batch, and a
          deadline only the AI found becomes a hard deadline a person checks (I15). Unread now: {r.texts_unread.length}.
        </li>
      </ul>
      <table className={styles.table}>
        <caption className={styles.note} style={{ textAlign: 'left' }}>
          What the rules and the AI reading found, text by text
        </caption>
        <thead>
          <tr>
            <th>Finding</th>
            <th className={styles.num}>Both</th>
            <th className={styles.num}>Rules only</th>
            <th className={styles.num}>AI reading only</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([param, c]) => (
            <tr key={param}>
              <td>{paramName(param, labels)}</td>
              <td className={styles.num}>{c.both}</td>
              <td className={styles.num}>{c.rules_only || ''}</td>
              <td className={styles.num}>{c.ai_only || ''}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
