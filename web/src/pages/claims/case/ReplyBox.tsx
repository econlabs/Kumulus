/**
 * The reply (11.1, 3): prefilled with the pipeline's checked suggestion (or Lena's saved text), its provenance, the
 * channel and recipient from the data, the [[LENA]] parts as fields, and the live check. "Send to the customer (simulated)" is
 * enabled only without block flags and open slots; when disabled, the reason stands next to it (E3).
 */
import { useRef, useState } from 'react';
import type { WorkItem } from '../../../domain/types';
import type { WorkspaceView } from '../../../domain/workspace';
import { fillSlot, parseSlots } from '../../../domain/placeholders';
import { currentReply, withAnswers } from '../../../domain/reply';
import { Button } from '../../../components/Button';
import { useData } from '../../../data/context';
import { provenanceOf, type Actions } from '../useActions';
import { useLiveCheck } from './useLiveCheck';
import { CheckBar } from './CheckBar';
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
  it: WorkItem;
  ws: WorkspaceView;
  now: number;
  readOnly: boolean;
  actions: Actions;
  onSent(): void;
}

export function ReplyBox({ it, ws, now, readOnly, actions, onSent }: ReplyBoxProps) {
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
  const empty = !text.trim();
  const reason = readOnly
    ? 'Open in another tab: nothing can be sent from here.'
    : empty
      ? 'Write the reply first.'
      : check.blocking.length
        ? `Blocked: ${check.blocking[0]!.message}`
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
      {slots.length > 0 && (
        <div className={styles.slots}>
          <p className={styles.sub}>To fill in ({slots.length})</p>
          {slots.map((s, i) => (
            <SlotField key={`${s.key ?? 'slot'}-${i}`} label={s.key ? (labels[s.key] ?? s.key) : 'Your decision'} prompt={s.prompt} onFill={(v) => edit(fillSlot(text, s, v))} />
          ))}
        </div>
      )}
      {msg?.before_sending.length ? (
        // Things the reply promises, so Lena does them too (Max, 7 Dec: a bare orange line was unclear).
        <div className={styles.beforeBox}>
          <p className={styles.sub}>Before you send: the reply promises this, so do it as well</p>
          <ul className={styles.before}>
            {msg.before_sending.map((b) => (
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
      <p className={styles.scope}>Sends only this reply. The required actions below each go out on their own.</p>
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

/** One [[LENA]] part: what the customer asked or what to decide, and a field for Lena's words. */
function SlotField({ label, prompt, onFill }: { label: string; prompt: string; onFill(value: string): void }) {
  const [value, setValue] = useState('');
  return (
    <div className={styles.slot}>
      <p>
        <strong>{label}</strong> <span className={styles.prompt}>{prompt}</span>
      </p>
      <div className={styles.slotRow}>
        <input value={value} onChange={(e) => setValue(e.target.value)} aria-label={`Your words for: ${label}`} placeholder="Your words, as the customer will read them" />
        <Button variant="secondary" disabled={!value.trim()} onClick={() => onFill(value.trim())}>
          Fill in
        </Button>
      </div>
    </div>
  );
}
