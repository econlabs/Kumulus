/**
 * The live check of a draft answer in every reply it fills (12.2, 14.4): how many replies would be ready, still
 * need Lena, or be blocked, and each flag with the replies it is raised on (open them from the list).
 */
import { CircleCheck, OctagonAlert, TriangleAlert } from 'lucide-react';
import { Link } from 'react-router';
import type { AnswerPreview } from '../../../domain/answers';
import { flagName } from '../../../copy/flags';
import { useData } from '../../../data/context';
import styles from './AnswerCheck.module.css';

export function AnswerCheck({ preview, draftEmpty }: { preview: AnswerPreview; draftEmpty: boolean }) {
  const { data, itemById } = useData();
  const { ready, needs_you: needsYou, blocked } = preview.byStatus;
  const total = preview.results.length;
  if (total === 0) return null;
  return (
    <section className={styles.check} aria-labelledby="answer-check-title" aria-live="polite">
      <h3 id="answer-check-title">In the {total} {total === 1 ? 'reply' : 'replies'}</h3>
      {draftEmpty ? (
        <p className={styles.lead}>Write the answer to see what it does in each reply.</p>
      ) : (
        <ul className={styles.counts}>
          <li className={styles.ready}>
            <CircleCheck size={15} strokeWidth={2} aria-hidden="true" /> {ready} ready to send
          </li>
          <li className={styles.needs}>
            <TriangleAlert size={15} strokeWidth={2} aria-hidden="true" /> {needsYou} still need you (another part, a warning, a step first)
          </li>
          <li className={styles.blocked}>
            <OctagonAlert size={15} strokeWidth={2} aria-hidden="true" /> {blocked} blocked
          </li>
        </ul>
      )}
      {preview.flags.length > 0 && (
        <ul className={styles.flags}>
          {preview.flags.map((f) => (
            <li key={f.id} className={f.severity === 'block' ? styles.block : f.severity === 'warn' ? styles.warn : styles.info}>
              <details>
                <summary>
                  <strong>{flagName(f.id, data.rules.checks)}</strong> in {f.items.length} {f.items.length === 1 ? 'reply' : 'replies'}
                </summary>
                <p className={styles.message}>{f.message}</p>
                <ul className={styles.items}>
                  {f.items.map((id) => (
                    <li key={id}>
                      <Link to={`/claims/${id}`}>
                        {itemById.get(id)?.customer.name ?? id}, {id}
                      </Link>
                    </li>
                  ))}
                </ul>
              </details>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
