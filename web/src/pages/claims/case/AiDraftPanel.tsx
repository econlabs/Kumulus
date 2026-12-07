/**
 * The Kumulus AI draft next to the reply (11.1, D4): read-only, with every problem the check found and its rule.
 * "Discard AI draft" records Lena's decision.
 */
import type { WorkItem } from '../../../domain/types';
import type { WorkspaceView } from '../../../domain/workspace';
import { Button } from '../../../components/Button';
import { RuleBadge } from '../format';
import type { Actions } from '../useActions';
import styles from './AiDraftPanel.module.css';

export function AiDraftPanel({ it, ws, actions, readOnly }: { it: WorkItem; ws: WorkspaceView; actions: Actions; readOnly: boolean }) {
  const discarded = new Set(ws.log.filter((a) => a.type === 'discard_ai_draft' && a.itemId === it.id).map((a) => String(a.payload.draft_id)));
  return (
    <div className={styles.panel}>
      {it.ai_drafts.map((d) => (
        <article key={d.draft_id} className={styles.draft}>
          <p className={styles.head}>
            AI draft {d.draft_id}, {d.verdict === 'block' ? 'blocked' : d.verdict}
            {discarded.has(d.draft_id) && <span className={styles.discarded}> · discarded by Lena</span>}
          </p>
          <pre className={styles.text}>{d.text}</pre>
          <ul className={styles.flags}>
            {d.flags.map((f, i) => (
              <li key={`${f.id}-${i}`}>
                <RuleBadge rule={f.rule} /> {f.message}
                {f.evidence && <q className={styles.evidence}>{f.evidence}</q>}
              </li>
            ))}
          </ul>
          {!discarded.has(d.draft_id) && !readOnly && (
            <Button variant="secondary" onClick={() => void actions.discardDraft(it, d.draft_id)}>
              Discard AI draft
            </Button>
          )}
        </article>
      ))}
    </div>
  );
}
