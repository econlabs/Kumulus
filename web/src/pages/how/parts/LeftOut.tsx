/** Part 11, what we left out and why (SPEC 2.2): memo question 2. */
import styles from './parts.module.css';

const LEFT_OUT: [string, string][] = [
  ['Really sending messages', 'A prototype with synthetic data; real channels need integration and sign-off. Every action is simulated and recorded in workspace.db.'],
  ['Login, roles, several handlers', 'The case is one handler on one morning. Roles add effort and show nothing new.'],
  ['Editing policies or claims', "The system of record stays Kumulus's core system, and the imported data stays unchanged. Lena's work is recorded next to the data, never in it."],
  ['Live data and integration', 'The case gives an export. A new export is a new run of the pipeline, and the app shows what changed.'],
  ['A view for the team lead', 'The rental extension goes to the team lead as a prepared request; approving it happens in their own tool.'],
  ['A language model in the app', "Determinism, cost, data protection, and the case's own question about autonomy. The AI's reading and Claude's texts are files that pass the same checks."],
  ['Grouping the list by channel, cover or district', "Each groups the list without changing what Lena does next: the reply channel is chosen per case, Teilkasko and Vollkasko both pay for hail, and a district is not a task. They are filters now. The one place that matters, 31 storm cars at one address, is named on the Overview (I26)."],
  ['Dark mode and a phone layout', 'Lena works on a laptop. The app works on a phone, but is not designed for it.'],
];

export function LeftOut() {
  return (
    <table className={styles.table}>
      <thead>
        <tr>
          <th>Left out</th>
          <th>Why</th>
        </tr>
      </thead>
      <tbody>
        {LEFT_OUT.map(([what, why]) => (
          <tr key={what}>
            <td>
              <strong>{what}</strong>
            </td>
            <td>{why}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
