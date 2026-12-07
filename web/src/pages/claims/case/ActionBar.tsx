/**
 * The action buttons of a case (11.2): the steps the handbook fixes, so Lena clicks instead of writing. Only the
 * buttons that apply are shown (caseButtons.ts); each writes one action into workspace.db. Actions that need words
 * or a date open a dialog first. Two cards: "Required actions" right under the head, numbered in the order to do
 * them, each with who it goes to, why and a dark button that opens only once the steps before it are done (the reply
 * to the customer follows as the next number and waits for all of them); "If needed" after the reply, light: hold,
 * close, split, reopen, a call nobody asked for. A prepared message to another party always reads "Send to …".
 */
import { useState, type ReactNode } from 'react';
import { Link2, Phone, Send, Scissors, CirclePause, Archive, Check, RotateCcw, Undo2, Scale } from 'lucide-react';
import type { WorkItem } from '../../../domain/types';
import type { WorkspaceView } from '../../../domain/workspace';
import { TEAM_NAME, dekraRequest, requiredActions, type CaseButton, type HandoverButton } from '../../../domain/caseButtons';
import { deadlinesBefore, holdProblem } from '../../../domain/hold';
import { endOfDay, formatDueShort, fromMin, toMin, type Clock } from '../../../domain/time';
import type { MetCheck } from '../../../domain/steps';
import { Button } from '../../../components/Button';
import { Dialog } from '../../../components/Dialog';
import { GrowingTextarea } from '../../../components/GrowingTextarea';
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
  /** Which card: the required actions (numbered, dark) or the optional ones under "If needed" (light). */
  part: 'required' | 'optional';
  it: WorkItem;
  ws: WorkspaceView;
  buttons: CaseButton[];
  clock: Clock;
  isMet: MetCheck;
  readOnly: boolean;
  actions: Actions;
  onDone(): void;
}

/** One required action: who it goes to (or what it is), why, and its button (locked until the steps before it are done) or what was done. */
interface RequiredRow {
  key: string;
  who: ReactNode;
  why: ReactNode;
  control(locked: boolean): ReactNode;
}

/** "the Personenschaden team" -> "Personenschaden team", as a row's heading. */
const heading = (name: string) => name.replace(/^the /, '').replace(/^./, (c) => c.toUpperCase());

export function ActionBar({ part, it, ws, buttons, clock, isMet, readOnly, actions, onDone }: ActionBarProps) {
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
  const holdUntil = until ? toMin(until) : null;
  const holdWarnings = holdUntil ? deadlinesBefore(it, holdUntil, isMet) : [];
  const sentTo = (party: 'lawyer' | 'customer', channel?: string) =>
    ws.messages.find((m) => m.itemId === it.id && m.toParty === party && (!channel || m.channel === channel)) ?? null;
  const done = (text: string, at: number) => (
    <span className={styles.sent}>
      <Check size={14} aria-hidden="true" /> {text}, {formatDueShort(at, clock.now)}
    </span>
  );
  /** The deadline a row answers: "Personenschaden handover, due 17:12". */
  const dueText = (kind: string | null) => {
    const d = kind ? it.deadlines.find((x) => x.kind === kind) : undefined;
    return d ? `${deadlineName(d.kind)}, due ${formatDueShort(toMin(d.due_at), clock.now)}` : null;
  };
  const r6 = it.rule_checks.find((r) => r.rule === 'R6');

  // The rows of the required card, in the order to do them.
  const rows: RequiredRow[] = [];
  for (const b of handover)
    rows.push({
      key: `handover-${b.team}`,
      who: heading(TEAM_NAME[b.team]),
      why: b.disabled ?? (b.team === 'dekra' ? `R6: ${r6?.case_why ?? 'the cost may exceed the threshold or is unclear.'}` : dueText(b.deadlineKind)),
      control: (locked) =>
        b.sentAt !== null ? (
          done(b.label.replace(/^Send/, 'Sent'), b.sentAt)
        ) : (
          <Button variant="primary" icon={<Send size={16} aria-hidden="true" />} disabled={readOnly || locked || Boolean(b.disabled)} title={b.disabled ?? undefined} onClick={() => start({ kind: 'handover', button: b }, b.message?.text ?? dekraRequest(it))}>
            {b.label}
          </Button>
        ),
    });
  for (const b of buttons) {
    if (b.id !== 'link') continue;
    const m = it.policy_matches[b.claimId];
    rows.push({
      key: `link-${b.claimId}`,
      who: `Policy link of ${b.claimId}`,
      why: m ? `${m.policy_id ?? 'No policy'}, found by ${[...new Set(m.evidence)].join(', ')} (${m.confidence} confidence, D-11). The reply names car and plate.` : null,
      control: (locked) => b.decision ? (
        <span className={styles.sent}>
          <Link2 size={14} aria-hidden="true" /> Link {b.decision}
        </span>
      ) : (
        <span className={styles.pair}>
          <Button variant="quiet" disabled={readOnly || locked} onClick={() => start({ kind: 'reject', claimId: b.claimId })}>
            Not this policy
          </Button>
          <Button variant="primary" icon={<Link2 size={16} aria-hidden="true" />} disabled={readOnly || locked} onClick={() => void actions.confirmLink(it, b.claimId)}>
            Confirm policy link
          </Button>
        </span>
      ),
    });
  }
  if (lawyer) {
    const sent = sentTo('lawyer');
    rows.push({
      key: 'lawyer',
      who: 'Lawyer',
      why: dueText('lawyer_response'),
      control: (locked) => sent ? (
        done('Sent to the lawyer', sent.at)
      ) : (
        <Button variant="primary" icon={<Scale size={16} aria-hidden="true" />} disabled={readOnly || locked} onClick={() => start({ kind: 'lawyer' })}>
          Send to the lawyer
        </Button>
      ),
    });
  }
  if (callAsked) {
    const logged = sentTo('customer', 'call');
    rows.push({
      key: 'call',
      who: 'Customer, by phone',
      why: it.signals.callback_requested
        ? 'The customer asked for a call. A logged call also counts as the reply.'
        : 'The customer needs extra care: call rather than write. A logged call also counts as the reply.',
      control: (locked) => logged ? (
        done('Call logged', logged.at)
      ) : (
        <Button variant="primary" icon={<Phone size={16} aria-hidden="true" />} disabled={readOnly || locked} onClick={() => start({ kind: 'call' })}>
          Call the customer and log it
        </Button>
      ),
    });
  }
  if (has('checked'))
    rows.push({
      key: 'checked',
      who: 'Nothing to send today',
      why: 'Check the case once; then it leaves your list.',
      control: (locked) => (
        <Button variant="primary" icon={<Check size={16} aria-hidden="true" />} disabled={readOnly || locked} onClick={() => void finish(() => actions.checked([it]), true)}>
          Checked, nothing to do
        </Button>
      ),
    });

  // The order to do them in is caseButtons.ts requiredActions; a step opens once every step before it is done.
  const steps = requiredActions(it, ws, buttons);
  const at = (key: string) => steps.findIndex((a) => a.key === key);
  rows.sort((a, b) => at(a.key) - at(b.key));
  const firstOpen = rows.findIndex((r) => {
    const a = steps[at(r.key)];
    return a !== undefined && !a.done && !a.blocked;
  });
  const lockedAt = (i: number) => firstOpen !== -1 && i > firstOpen && !steps[at(rows[i]!.key)]?.done;

  return (
    <section className={part === 'required' ? styles.bar : `${styles.bar} ${styles.optional}`} aria-labelledby={`actions-${part}-title`}>
      {part === 'required' ? (
        <>
          <h3 id="actions-required-title" className={styles.title}>
            Required actions
          </h3>
          <ol className={styles.rows}>
            {rows.map((r, i) => (
              <li key={r.key} className={styles.rowItem}>
                <span className={styles.n} aria-hidden="true">
                  {i + 1}
                </span>
                <div className={styles.what}>
                  <p className={styles.who}>{r.who}</p>
                  {r.why && <p className={styles.why}>{r.why}</p>}
                  {lockedAt(i) && <p className={styles.after}>After step {firstOpen + 1}</p>}
                </div>
                <div className={styles.control}>{r.control(lockedAt(i))}</div>
              </li>
            ))}
          </ol>
        </>
      ) : (
        <div className={styles.optionalRow}>
          <h3 id="actions-optional-title" className={styles.sub}>
            If needed
          </h3>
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
      )}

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
            <GrowingTextarea value={text} onChange={(e) => setText(e.target.value)} />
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
            <GrowingTextarea value={text} onChange={(e) => setText(e.target.value)} />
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
