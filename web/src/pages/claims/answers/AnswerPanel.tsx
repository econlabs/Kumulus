/**
 * Answer once (SPEC 12.2, decision D6), the right side of `#/claims/answers?intent=…`: one question type, the
 * customers who asked it, its basis in the handbook (or the badge that the handbook has none), Claude's suggested
 * answer to edit, the live check of that answer in every reply it fills, and "Use this answer in n replies".
 *
 * "Please call me" shows the call guide first: the call is the answer. Its short written answer only tells the
 * customer that the call is coming, so a written first reply (a do-not-drive message, say) doesn't wait for it.
 */
import { useDeferredValue, useMemo, useState } from 'react';
import { Link } from 'react-router';
import { useData } from '../../../data/context';
import { useDb } from '../../../db/context';
import { useClock } from '../../../state/useClock';
import { answerProblem, answerTargets, previewAnswer } from '../../../domain/answers';
import { makeLiveCheck } from '../../../domain/reply';
import { formatTime } from '../../../domain/time';
import type { QuestionCluster } from '../../../domain/types';
import { Button } from '../../../components/Button';
import { WithTerms } from '../../../components/WithTerms';
import type { ClaimsList } from '../useClaimsList';
import type { Actions } from '../useActions';
import { RuleBadge } from '../format';
import { AnswerCheck } from './AnswerCheck';
import { Quotes } from './Quotes';
import styles from './AnswerPanel.module.css';

interface AnswerPanelProps {
  cluster: QuestionCluster;
  list: ClaimsList;
  actions: Actions;
}

export function AnswerPanel({ cluster, list, actions }: AnswerPanelProps) {
  const { data } = useData();
  const { workspace, info } = useDb();
  const clock = useClock();
  const approved = workspace.answers.get(cluster.intent) ?? null;
  const suggested = cluster.answer?.text ?? '';
  // The panel is keyed by the question type, so a new type starts from its approved or suggested answer.
  const [draft, setDraft] = useState(approved?.text ?? suggested);
  const [saving, setSaving] = useState(false);
  const deferred = useDeferredValue(draft);

  const targets = useMemo(
    () => answerTargets(data.work_items, workspace, cluster.intent, (id) => list.rows.get(id)?.done ?? false),
    [data, workspace, cluster.intent, list.rows],
  );
  const live = useMemo(() => makeLiveCheck(data, clock.now), [data, clock.now]);
  const preview = useMemo(
    () => previewAnswer(targets.prepared, workspace, cluster.intent, deferred, live),
    [targets.prepared, workspace, cluster.intent, deferred, live],
  );

  const n = targets.prepared.length;
  const unchanged = approved !== null && draft.trim() === approved.text;
  const reason = info.readOnly
    ? 'Open in another tab: nothing can be approved from here.'
    : n === 0
      ? 'No open reply has this question any more.'
      : answerProblem(draft);
  const label = unchanged
    ? `Used in ${n} ${n === 1 ? 'reply' : 'replies'}`
    : approved
      ? `Use the changed answer in ${n} ${n === 1 ? 'reply' : 'replies'}`
      : `Use this answer in ${n} ${n === 1 ? 'reply' : 'replies'}`;

  const approve = async () => {
    setSaving(true);
    try {
      await actions.approveAnswer(cluster.intent, draft.trim(), n);
    } finally {
      setSaving(false);
    }
  };

  const gap = cluster.answer?.handbook_gap ?? false;
  const basis = cluster.answer?.basis ?? [];
  return (
    <article className={styles.panel} aria-labelledby="answer-title">
      <header className={styles.head}>
        <p className={styles.kicker}>Answer once</p>
        <h2 id="answer-title" className={styles.title}>
          {cluster.label}
        </h2>
        <p className={styles.meta}>
          {cluster.count} {cluster.count === 1 ? 'customer asked' : 'customers asked'}; {n} open {n === 1 ? 'reply has' : 'replies have'} this
          part to fill in.
        </p>
      </header>

      <section className={styles.basis} aria-label="Basis">
        {gap ? (
          <p className={styles.gap}>Not covered by the handbook: you decide.</p>
        ) : (
          <p>
            Basis:{' '}
            {basis.map((b) => (
              <span key={b} className={styles.basisItem}>
                {/^(R[1-7]|MOB)$/.test(b) ? <RuleBadge rule={b} /> : <WithTerms text={b} />}
              </span>
            ))}
          </p>
        )}
        {cluster.hint && <p className={styles.hint}>{cluster.hint}</p>}
      </section>

      {cluster.answer?.guide && (
        <section className={styles.guide} aria-labelledby="guide-title">
          <h3 id="guide-title">The call is the answer</h3>
          <p>
            <WithTerms text={cluster.answer.guide} />
          </p>
          <Link to="/claims?step=call">Open step 5d, Calls</Link>
        </section>
      )}

      <section className={styles.editor} aria-labelledby="draft-title">
        <h3 id="draft-title">{cluster.answer?.guide ? 'Written answer until you call' : 'The answer, as the customer reads it'}</h3>
        <p className={styles.origin}>
          {approved
            ? `You approved this answer at ${formatTime(approved.at)}.`
            : cluster.answer?.origin === 'claude'
              ? 'Written by Claude in advance and checked like every reply. Edit it as you need.'
              : 'Edit it as you need.'}
        </p>
        <textarea
          className={styles.text}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          readOnly={info.readOnly}
          rows={Math.min(10, Math.max(4, Math.ceil(draft.length / 90) + 1))}
          aria-label={`Answer to: ${cluster.label}`}
          spellCheck
        />
        {draft !== suggested && suggested && (
          <Button variant="quiet" onClick={() => setDraft(suggested)}>
            Back to Claude&apos;s suggestion
          </Button>
        )}
      </section>

      <AnswerCheck preview={preview} draftEmpty={!deferred.trim()} />

      <div className={styles.actions}>
        <Button variant="primary" disabled={Boolean(reason) || unchanged || saving} onClick={() => void approve()}>
          {label}
        </Button>
        {reason && <span className={styles.reason}>{reason}</span>}
        {!reason && !unchanged && (
          <span className={styles.note}>Nothing is sent: the answer goes into the replies, and you send them from the list.</span>
        )}
      </div>

      {targets.own.length > 0 && (
        <section className={styles.own} aria-label="Replies you edited">
          <p>
            {targets.own.length} {targets.own.length === 1 ? 'reply you edited keeps' : 'replies you edited keep'} your words. Open{' '}
            {targets.own.length === 1 ? 'it' : 'them'} to fill in the approved answer:
          </p>
          <ul>
            {targets.own.map((it) => (
              <li key={it.id}>
                <Link to={`/claims/${it.id}`}>
                  {it.customer.name}, {it.id}
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}

      <Quotes cluster={cluster} />
    </article>
  );
}
