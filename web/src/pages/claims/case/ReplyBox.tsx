/**
 * The reply (11.1, 3): prefilled with the pipeline's checked suggestion (or Lena's saved text), its provenance, the
 * channel and recipient from the data, the [[LENA]] parts as fields, and the live check. "Send to the customer (simulated)" is
 * enabled only without block flags and open slots; when disabled, the reason stands next to it (E3). After required
 * actions it carries the next number (I31); a pending AI draft that breaks handbook rules is named here, where it
 * would go out, instead of as a red "violated" over the whole case.
 */
import { useRef, useState } from 'react';
import type { WorkItem } from '../../../domain/types';
import type { WorkspaceView } from '../../../domain/workspace';
import { fillSlot, parseSlots } from '../../../domain/placeholders';
import { currentReply, withAnswers } from '../../../domain/reply';
import { Button } from '../../../components/Button';
import { useData } from '../../../data/context';
import { provenanceOf, type Actions } from '../useActions';
import { promiseKept } from '../../../domain/caseButtons';
import { useLiveCheck } from './useLiveCheck';
import { CheckBar } from './CheckBar';
import { InputRequired } from './InputRequired';
import { AiDraftPanel } from './AiDraftPanel';
import styles from './ReplyBox.module.css';

const CHANNEL_NAMES: Record<string, string> = { app: 'Kumulus app', email: 'Email', whatsapp: 'WhatsApp', sms: 'SMS' };
const PROVENANCE: Record<string, string> = {
  template: 'Template',
  claude: 'Claude suggestion',
  answers: 'Suggestion with your approved answers',
  lena: 'Edited by Lena',
  ai_draft_edited: 'From the AI draft',
};

interface ReplyBoxProps {
  /** The reply's number after the required actions (1..n), or null when nothing comes before it. */
  step?: number | null;
  /** The first required step still open ("1", "Send to Dekra"): the reply goes out only after it, or null. */
  waitFor?: { n: number; label: string } | null;
  it: WorkItem;
  ws: WorkspaceView;
  now: number;
  readOnly: boolean;
  actions: Actions;
  onSent(): void;
}

/** "AI draft DR-70640 isn't used: it breaks R2 and COVER." for each pending AI draft that breaks a handbook rule. */
function draftNotes(it: WorkItem): string[] {
  const rules = new Map<string, string[]>();
  for (const r of it.rule_checks) for (const d of r.drafts_breaking) rules.set(d, [...(rules.get(d) ?? []), r.rule]);
  return [...rules].map(([d, rs]) => `AI draft ${d} isn't used: it breaks ${rs.length > 1 ? `${rs.slice(0, -1).join(', ')} and ${rs.at(-1)}` : rs[0]}.`);
}

export function ReplyBox({ step = null, waitFor = null, it, ws, now, readOnly, actions, onSent }: ReplyBoxProps) {
  const { data } = useData();
  // The prepared reply with the answers Lena approved once (D6), or the policy-number request after a rejected link.
  const reply = currentReply(it, ws);
  const { msg, base, rejected } = reply;
  const [text, setText] = useState(() => reply.text);
  const [writing, setWriting] = useState(Boolean(msg) || ws.texts.has(it.id));
  const [showDraft, setShowDraft] = useState(false);
  const [sending, setSending] = useState(false);
  const check = useLiveCheck(it, rejected ? null : msg, text, ws, now);
  const slots = parseSlots(text);
  // Approved answers whose slots are still open in the text Lena is editing ("An approved answer is available").
  const available = [...new Set(slots.flatMap((sl) => (sl.key && ws.answers.has(sl.key) ? [sl.key] : [])))];
  const labels = Object.fromEntries(data.summary.question_clusters.map((c) => [c.intent, c.label]));
  const saveTimer = useRef<number | undefined>(undefined);

  // When the case's prepared reply changes (a link rejected, an answer approved), start from it unless Lena has her
  // own text (adjusting state while rendering, as React recommends instead of an effect).
  const [seenBase, setSeenBase] = useState(base);
  if (seenBase !== base) {
    setSeenBase(base);
    if (!ws.texts.has(it.id)) setText(base);
  }

  /** Edit the text and keep it (autosave, 14.1); the unchanged suggestion is not stored. */
  const edit = (value: string) => {
    setText(value);
    window.clearTimeout(saveTimer.current);
    if (readOnly) return;
    saveTimer.current = window.setTimeout(() => void actions.saveText(it.id, value === base ? null : value), 600);
  };

  const provenance = provenanceOf(msg, text);
  const promises = (msg?.before_sending ?? []).filter((b) => !promiseKept(b, it, ws));
  const empty = !text.trim();
  const reason = readOnly
    ? 'Open in another tab: nothing can be sent from here.'
    : waitFor
      ? `First step ${waitFor.n}: ${waitFor.label}.`
      : empty
        ? 'Write the reply first.'
        : check.blocking.length
          ? `Can't be sent yet: see the ${check.blocking.length === 1 ? 'point' : `${check.blocking.length} points`} in red above.`
          : null;

  const send = async () => {
    setSending(true);
    try {
      await actions.sendReplies([{ it, text, flags: check.flags, provenance, subject: msg?.subject ?? null }]);
      window.clearTimeout(saveTimer.current);
      await actions.saveText(it.id, null);
      onSent();
    } finally {
      setSending(false);
    }
  };

  if (!writing)
    return (
      <section className={styles.reply} aria-labelledby="reply-title">
        <h3 id="reply-title" className={styles.title}>
          {step && <span className={styles.n}>{step}</span>}
          Reply to the customer
        </h3>
        <p className={styles.none}>Nothing needs to go to the customer from this case today.</p>
        <Button variant="quiet" onClick={() => setWriting(true)}>
          Write a reply anyway
        </Button>
      </section>
    );

  return (
    <section className={styles.reply} aria-labelledby="reply-title">
      <div className={styles.head}>
        <h3 id="reply-title" className={styles.title}>
          {step && <span className={styles.n}>{step}</span>}
          {rejected ? 'Policy not found: ask the customer' : 'Reply to the customer'}
        </h3>
        <span className={styles.badge}>
          {msg && text === msg.text ? PROVENANCE[provenance] : msg && text === base ? PROVENANCE.answers : PROVENANCE.lena}
        </span>
      </div>
      <p className={styles.route}>
        {/* An app message has no address of its own ("Kumulus app"), so it names the customer instead. */}
        {routeTo(CHANNEL_NAMES[it.reply_channel] ?? it.reply_channel, (rejected ? msg?.recipient : it.customer.contact) || '–', it.customer.name)}
        {msg?.basis.length ? <span className={styles.basis}> · Based on {msg.basis.join(', ')}</span> : null}
      </p>
      <textarea
        className={styles.text}
        value={text}
        onChange={(e) => edit(e.target.value)}
        readOnly={readOnly}
        aria-label="Reply text"
        spellCheck
        rows={Math.min(18, Math.max(8, text.split('\n').length + 2))}
      />
      {available.length > 0 && (
        <div className={styles.available}>
          <p>
            An approved answer is available for {available.map((k) => labels[k] ?? k).join(', ')}. Your text keeps its own
            words until you fill it in.
          </p>
          <Button variant="secondary" onClick={() => edit(withAnswers(text, ws.answers))}>
            Fill in the approved answer
          </Button>
        </div>
      )}
      <InputRequired slots={slots} labels={labels} onFill={(s, v) => edit(fillSlot(text, s, v))} />
      {promises.length ? (
        // Things the reply promises, so Lena does them too; one a handover already kept is gone.
        <div className={styles.beforeBox}>
          <p className={styles.sub}>Before you send: the reply promises this, so do it as well</p>
          <ul className={styles.before}>
            {promises.map((b) => (
              <li key={b}>{b}</li>
            ))}
          </ul>
        </div>
      ) : null}
      <CheckBar check={check} />
      <div className={styles.actions}>
        <Button variant="primary" disabled={Boolean(reason) || sending} onClick={() => void send()}>
          Send to the customer (simulated)
        </Button>
        {reason && <span className={styles.reason}>{reason}</span>}
        <span className={styles.spacer} />
        {text !== base && msg && (
          <Button variant="quiet" onClick={() => edit(base)}>
            Back to the suggestion
          </Button>
        )}
        {it.ai_drafts.length > 0 && (
          <Button variant="quiet" onClick={() => setShowDraft(!showDraft)} aria-expanded={showDraft}>
            {showDraft ? 'Hide the AI draft' : 'Show the AI draft'}
          </Button>
        )}
      </div>
      {draftNotes(it).map((n) => (
        <p key={n} className={styles.draftNote}>
          {n}
        </p>
      ))}
      {showDraft && <AiDraftPanel it={it} ws={ws} actions={actions} readOnly={readOnly} />}
    </section>
  );
}

/** "Email to x@y.de", or "Kumulus app message to Ms Eder" where the contact is just the channel's name. */
function routeTo(channel: string, contact: string, name: string) {
  return contact === channel ? (
    <>
      {channel} message to <strong>{name}</strong>
    </>
  ) : (
    <>
      {channel} to <strong>{contact}</strong>
    </>
  );
}

