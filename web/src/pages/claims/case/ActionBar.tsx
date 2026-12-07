/**
 * The action buttons of a case (11.2): the steps the handbook fixes, so Lena clicks instead of writing. Only the
 * buttons that apply are shown (caseButtons.ts); each writes one action into workspace.db. Actions that need words
 * or a date open a dialog first. The required ones (Max, 7 Dec: "are they optional?") stand first, large, centred
 * and dark (primary), with how many there are; hold, close, split and reopen follow light under "If needed". A
 * prepared message to another party always reads "Send to …".
 */
import { useState } from 'react';
import { Link2, Phone, Send, Scissors, CirclePause, Archive, Check, RotateCcw, Undo2, Scale } from 'lucide-react';
import type { WorkItem } from '../../../domain/types';
import type { WorkspaceView } from '../../../domain/workspace';
import { requiredActions, type CaseButton, type HandoverButton } from '../../../domain/caseButtons';
import { deadlinesBefore, holdProblem } from '../../../domain/hold';
import { endOfDay, formatDueShort, fromMin, toMin, type Clock } from '../../../domain/time';
import type { MetCheck } from '../../../domain/steps';
import { Button } from '../../../components/Button';
import { Dialog } from '../../../components/Dialog';
import { Term } from '../../../components/Term';
import { useData } from '../../../data/context';
import { workdayStart } from '../../../state/clock';
import { deadlineName } from '../../../copy/deadlines';
import type { Actions } from '../useActions';
import styles from './ActionBar.module.css';

type Open =
  | { kind: 'handover'; button: HandoverButton }
  | { kind: 'call' | 'lawyer' | 'hold' | 'close' | 'split' | 'reject'; claimId?: string }
  | null;

interface ActionBarProps {
  it: WorkItem;
  ws: WorkspaceView;
  buttons: CaseButton[];
  clock: Clock;
  isMet: MetCheck;
  readOnly: boolean;
  actions: Actions;
  onDone(): void;
}

/** The text of a Dekra assessment request, from the case's own data. */
function dekraRequest(it: WorkItem): string {
  return [
    `Assessment request for claim ${it.id}`,
    `Vehicle: ${it.policy ? `${it.policy.vehicle}, ${it.policy.plate}` : 'see claim'}`,
    `Location: ${it.location}`,
    `Damage: ${it.headline}`,
    `Customer: ${it.customer.name}, ${it.customer.phone || it.customer.email || it.customer.contact}`,
    '',
    'Please contact the customer to arrange the assessment.',
    '',
    'Lena Huber, Motor Claims, Kumulus Versicherung',
  ].join('\n');
}

export function ActionBar({ it, ws, buttons, clock, isMet, readOnly, actions, onDone }: ActionBarProps) {
  const { data } = useData();
  const [open, setOpen] = useState<Open>(null);
  const [text, setText] = useState('');
  const [until, setUntil] = useState('');
  const lastAction = [...ws.log].reverse().find((a) => a.itemId === it.id);

  const start = (o: NonNullable<Open>, initial = '') => {
    setText(initial);
    if (o.kind === 'hold') setUntil(fromMin(workdayStart(data, endOfDay(clock.now))));
    setOpen(o);
  };
  const finish = async (run: () => Promise<unknown>, next = false) => {
    await run();
    setOpen(null);
    if (next) onDone();
  };

  const handover = buttons.filter((b): b is HandoverButton => b.id === 'handover');
  const lawyer = buttons.find((b): b is Extract<CaseButton, { id: 'lawyer' }> => b.id === 'lawyer');
  const has = (id: CaseButton['id']) => buttons.some((b) => b.id === id);
  // Required: what the handbook or the pipeline asks for on this case (handovers, Dekra, the lawyer, a link decision,
  // a requested call, "checked" in step 7). Optional: hold, close, split, reopen, a call nobody asked for (Max, 7 Dec).
  const callAsked = buttons.some((b) => b.id === 'log_call' && b.suggested);
  const requiredCount = requiredActions(it, ws, buttons).length;
  const holdUntil = until ? toMin(until) : null;
  const holdWarnings = holdUntil ? deadlinesBefore(it, holdUntil, isMet) : [];

  return (
    <section className={styles.bar} aria-labelledby="actions-title">
      <div>
        <h3 id="actions-title" className={styles.title}>
          {requiredCount > 0 ? 'Required actions' : 'Actions'}
        </h3>
        <p className={styles.lead}>
          {requiredCount === 0
            ? 'Nothing is required for this case beyond the reply above.'
            : requiredCount === 1
              ? 'Do this one. It opens its own prepared message and goes out on its own, separately from the reply above.'
              : `Do all ${requiredCount}. Each opens its own prepared message and goes out on its own, separately from the reply above.`}
        </p>
      </div>
      {requiredCount > 0 && (
        <div className={`${styles.buttons} ${styles.required}`}>
          {handover.map((b) =>
            b.sentAt !== null ? (
              <span key={b.team} className={styles.sent}>
                <Check size={14} aria-hidden="true" /> {b.label.replace(/^Send/, 'Sent')}, {formatDueShort(b.sentAt, clock.now)}
              </span>
            ) : (
              <Button key={b.team} variant="primary" className={styles.big} icon={<Send size={17} aria-hidden="true" />} disabled={readOnly || Boolean(b.disabled)} title={b.disabled ?? undefined} onClick={() => start({ kind: 'handover', button: b }, b.message?.text ?? dekraRequest(it))}>
                {b.label}
              </Button>
            ),
          )}
          {buttons
            .filter((b) => b.id === 'link')
            .map((b) =>
              b.id === 'link' && b.decision ? (
                <span key={b.claimId} className={styles.sent}>
                  <Link2 size={14} aria-hidden="true" /> Link of {b.claimId} {b.decision}
                </span>
              ) : b.id === 'link' ? (
                <span key={b.claimId} className={styles.pair}>
                  <Button variant="primary" className={styles.big} icon={<Link2 size={17} aria-hidden="true" />} disabled={readOnly} onClick={() => void actions.confirmLink(it, b.claimId)}>
                    Confirm policy link
                  </Button>
                  <Button variant="quiet" disabled={readOnly} onClick={() => start({ kind: 'reject', claimId: b.claimId })}>
                    Not this policy
                  </Button>
                </span>
              ) : null,
            )}
          {lawyer && (
            <Button variant="primary" className={styles.big} icon={<Scale size={17} aria-hidden="true" />} disabled={readOnly} onClick={() => start({ kind: 'lawyer' })}>
              Send to the lawyer
            </Button>
          )}
          {callAsked && (
            <Button variant="primary" className={styles.big} icon={<Phone size={17} aria-hidden="true" />} disabled={readOnly} onClick={() => start({ kind: 'call' })}>
              Call the customer and log it
            </Button>
          )}
          {has('checked') && (
            <Button variant="primary" className={styles.big} icon={<Check size={17} aria-hidden="true" />} disabled={readOnly} onClick={() => void finish(() => actions.checked([it]), true)}>
              Checked, nothing to do
            </Button>
          )}
        </div>
      )}
      {callAsked && <p className={styles.note}>The customer asked for a call or needs extra care; a logged call also counts as the reply.</p>}

      <div className={styles.optional}>
        <p className={styles.sub}>If needed</p>
        <div className={styles.buttons}>
          {has('log_call') && !callAsked && (
            <Button icon={<Phone size={15} aria-hidden="true" />} disabled={readOnly} onClick={() => start({ kind: 'call' })}>
              Log call
            </Button>
          )}
          {has('split') && (
            <Button icon={<Scissors size={15} aria-hidden="true" />} disabled={readOnly} onClick={() => start({ kind: 'split', claimId: it.duplicate_claim_ids[0] })}>
              Not the same damage
            </Button>
          )}
          {has('hold') && (
            <Button icon={<CirclePause size={15} aria-hidden="true" />} disabled={readOnly} onClick={() => start({ kind: 'hold' })}>
              Put on hold
            </Button>
          )}
          {has('close') && (
            <Button icon={<Archive size={15} aria-hidden="true" />} disabled={readOnly} onClick={() => start({ kind: 'close' })}>
              Close
            </Button>
          )}
          {has('reopen') && (
            <Button icon={<RotateCcw size={15} aria-hidden="true" />} disabled={readOnly} onClick={() => void actions.reopen(it)}>
              Reopen
            </Button>
          )}
          {lastAction && !readOnly && (
            <Button variant="quiet" icon={<Undo2 size={14} aria-hidden="true" />} onClick={() => void actions.undo(lastAction.id)}>
              Undo the last action
            </Button>
          )}
        </div>
      </div>

      {open?.kind === 'handover' && (
        <Dialog
          open
          onOpenChange={(o) => !o && setOpen(null)}
          wide
          title={open.button.label}
          description={
            <>
              {open.button.message ? `To ${open.button.message.recipient}. ` : ''}
              {open.button.deadlineKind ? `Meets the deadline "${deadlineName(open.button.deadlineKind)}".` : 'Meets no deadline; the customer reply stays the step.'}
            </>
          }
          confirm={`${open.button.label} (simulated)`}
          blocked={text.trim() ? null : 'The handover needs a text.'}
          onConfirm={() =>
            void finish(
              () => actions.handover(it, { toTeam: open.button.team, subject: open.button.message?.subject ?? `Claim ${it.id}`, body: text, answersDeadline: open.button.deadlineKind }),
            )
          }
        >
          <label>
            Text
            <textarea value={text} onChange={(e) => setText(e.target.value)} />
          </label>
        </Dialog>
      )}
      {open?.kind === 'call' && (
        <Dialog
          open
          onOpenChange={(o) => !o && setOpen(null)}
          title="Log call"
          description={`A call with ${it.customer.name} (${it.customer.phone || 'no phone on file'}) counts as the reply (D-9). Note what you agreed.`}
          confirm="Log call"
          blocked={text.trim() ? null : 'Note what you agreed on the call.'}
          onConfirm={() => void finish(() => actions.logCall(it, text.trim()), true)}
        >
          <label>
            What you agreed
            <textarea value={text} onChange={(e) => setText(e.target.value)} placeholder="Photos by e-mail tonight; Dekra will call; told not to drive." />
          </label>
        </Dialog>
      )}
      {open?.kind === 'lawyer' && (
        <Dialog
          open
          onOpenChange={(o) => !o && setOpen(null)}
          wide
          title="Send to the lawyer"
          description={
            <>
              The handbook names no team for an <Term term="Anspruchsschreiben" />, so you decide (I10). Check who the claimant is before confirming anything (R1).
            </>
          }
          confirm="Send to the lawyer (simulated)"
          blocked={text.trim() ? null : 'Write the answer first.'}
          onConfirm={() => void finish(() => actions.answerLawyer(it, text, lawyer?.recipient ?? null), true)}
        >
          <label>
            Your answer
            <textarea value={text} onChange={(e) => setText(e.target.value)} />
          </label>
        </Dialog>
      )}
      {open?.kind === 'reject' && (
        <Dialog
          open
          onOpenChange={(o) => !o && setOpen(null)}
          title="Not this policy"
          description="The case then has no policy: its reply asks the customer for the policy number and names neither car nor plate (I18)."
          confirm="Reject the link"
          onConfirm={() => void finish(() => actions.rejectLink(it, open.claimId!))}
        />
      )}
      {open?.kind === 'split' && (
        <Dialog
          open
          onOpenChange={(o) => !o && setOpen(null)}
          title="Not the same damage"
          description="The merged claim becomes a case of its own on the next pipeline run (R4, P18). Say why."
          confirm="Record: not the same damage"
          blocked={text.trim() ? null : 'Say why it is not the same damage.'}
          onConfirm={() => void finish(() => actions.split(it, open.claimId!, text.trim()))}
        >
          {it.duplicate_claim_ids.length > 1 && (
            <label>
              Claim
              <select value={open.claimId} onChange={(e) => setOpen({ kind: 'split', claimId: e.target.value })}>
                {it.duplicate_claim_ids.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            </label>
          )}
          <label>
            Reason
            <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Different car" />
          </label>
        </Dialog>
      )}
      {open?.kind === 'hold' && (
        <Dialog
          open
          onOpenChange={(o) => !o && setOpen(null)}
          title="Put on hold"
          description="The case waits in “On hold” until the date and then returns to its step by itself."
          confirm="Put on hold"
          blocked={holdProblem(holdUntil, text, clock)}
          onConfirm={() => void finish(() => actions.hold(it, until, text.trim()), true)}
        >
          <label>
            Comes back on
            <input type="datetime-local" value={until} min={fromMin(clock.now)} onChange={(e) => setUntil(e.target.value)} />
          </label>
          <label>
            Reason
            <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Customer abroad until Wednesday" />
          </label>
          {holdWarnings.length > 0 && (
            <div className={styles.warning} role="note">
              A hold never hides a deadline. These fall due before that date, and the case comes back to step 1 when they are
              near (D-12, D-14):
              <ul>
                {holdWarnings.map((d) => (
                  <li key={d.kind}>
                    {deadlineName(d.kind)}, {formatDueShort(toMin(d.due_at), clock.now)}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </Dialog>
      )}
      {open?.kind === 'close' && (
        <Dialog
          open
          onOpenChange={(o) => !o && setOpen(null)}
          title="Close the case"
          description="The case needs nothing more. A new message from the customer opens it again (I18)."
          confirm="Close"
          onConfirm={() => void finish(() => actions.close(it, text.trim() || null), true)}
        >
          <label>
            Note (optional)
            <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Paid and confirmed" />
          </label>
        </Dialog>
      )}
    </section>
  );
}
