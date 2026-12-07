/**
 * Which action buttons a case shows (SPEC 11.2): only the ones that apply, taken from the pipeline's prepared
 * messages, deadlines, handbook check and actions, and from what Lena already did. The app decides no rule here:
 * the Reparaturfreigabe button, for example, is enabled only where the pipeline found the estimate within the
 * tolerance (R3), and a handover names the deadline rules.json says it meets.
 */
import type { SuggestedMessage, Thresholds, WorkItem, WorkspaceRules } from './types';
import type { WorkspaceView } from './workspace';
import type { StepId } from './steps';
import { internalMessages } from './caseState';

export type Team = 'personenschaden' | 'workshop' | 'team_lead' | 'dekra';

/** The pipeline's internal recipients as workspace teams (app_internal.to_team). */
const TEAM_OF: Record<string, Team> = { personenschaden_team: 'personenschaden', workshop: 'workshop', team_lead: 'team_lead' };

/** Who a prepared internal message goes to, as the case view and the history name them. */
export const TEAM_NAME: Record<Team, string> = {
  personenschaden: 'the Personenschaden team',
  workshop: 'the workshop',
  team_lead: 'the team lead',
  dekra: 'Dekra',
};

/** Every prepared message to another party reads "Send to …" (Max, 7 Dec); the dialog shows what goes out. */
const HANDOVER_LABEL: Record<Team, string> = {
  personenschaden: `Send to ${TEAM_NAME.personenschaden}`,
  workshop: `Send to ${TEAM_NAME.workshop}`,
  team_lead: `Send to ${TEAM_NAME.team_lead}`,
  dekra: `Send to ${TEAM_NAME.dekra}`,
};

export interface HandoverButton {
  id: 'handover';
  team: Team;
  label: string;
  message: SuggestedMessage | null;
  /** The deadline kind this handover meets (rules.json workspace.deadline_met_by), or null. */
  deadlineKind: string | null;
  /** Why it can't be sent, or null. */
  disabled: string | null;
  /** When Lena already sent it (wall-clock minutes), or null. */
  sentAt: number | null;
}

export type CaseButton =
  | HandoverButton
  | { id: 'log_call'; suggested: boolean }
  | { id: 'lawyer'; recipient: string | null }
  | { id: 'link'; claimId: string; decision: 'confirmed' | 'rejected' | null }
  | { id: 'split'; claims: string[] }
  | { id: 'hold' }
  | { id: 'close' }
  | { id: 'checked' }
  | { id: 'reopen' };

/** The deadline kind a handover to `team` meets on this item, if rules.json allows one. */
function deadlineFor(it: WorkItem, team: Team, rules: WorkspaceRules): string | null {
  const kind = it.deadlines.map((d) => d.kind).find((k) => rules.deadline_met_by[k]?.handover === team);
  return kind ?? null;
}

/** Why a handover can't go out, from the pipeline's facts (R3: the estimate must be within the tolerance). */
function handoverBlocked(it: WorkItem, team: Team, t: Thresholds): string | null {
  if (team !== 'workshop') return null;
  const approval = it.deadlines.find((d) => d.kind === 'repair_approval');
  if (approval?.data && approval.data.within_tolerance === false)
    return `The estimate is more than ${t.approval_tolerance_pct} % above the assessor's figure, so the handbook doesn't allow the approval (R3).`;
  return null;
}

export interface ButtonContext {
  it: WorkItem;
  ws: WorkspaceView;
  step: StepId;
  /** Whether the case still has an open deadline (Close only when nothing is open). */
  hasOpenDeadline: boolean;
  rules: WorkspaceRules;
  thresholds: Thresholds;
}

/** A required action of a case and whether Lena has done it (Max, 7 Dec: "are these optional?"). */
export interface RequiredAction {
  label: string;
  done: boolean;
}

/**
 * The actions the handbook or the pipeline requires on a case, as opposed to hold, close, split and reopen, which
 * are Lena's choice: the prepared handovers and Dekra (R6), a policy link to decide (D-11), the lawyer's letter
 * (I10), a call the customer asked for (D-9), and "checked" in step 7. Done is read from her work (workspace.db).
 */
export function requiredActions(it: WorkItem, ws: WorkspaceView, buttons: CaseButton[]): RequiredAction[] {
  const out: RequiredAction[] = [];
  const sent = (party: 'lawyer' | 'customer', channel?: string) =>
    ws.messages.some((m) => m.itemId === it.id && m.toParty === party && (!channel || m.channel === channel));
  for (const b of buttons) {
    if (b.id === 'handover') out.push({ label: b.label, done: b.sentAt !== null });
    else if (b.id === 'link') out.push({ label: `Confirm or reject the policy link of ${b.claimId}`, done: b.decision !== null });
    else if (b.id === 'lawyer') out.push({ label: 'Send to the lawyer', done: sent('lawyer') });
    else if (b.id === 'log_call' && b.suggested) out.push({ label: 'Call the customer and log it', done: sent('customer', 'call') });
    else if (b.id === 'checked') out.push({ label: 'Mark it checked, nothing to do', done: false });
  }
  return out;
}

export function caseButtons({ it, ws, step, hasOpenDeadline, rules, thresholds }: ButtonContext): CaseButton[] {
  const out: CaseButton[] = [];
  const sentTo = (team: Team) => ws.handovers.filter((h) => h.itemId === it.id && h.toTeam === team).map((h) => h.at)[0] ?? null;

  // Handovers the pipeline prepared (Personenschaden, Reparaturfreigabe, rental extension).
  for (const message of internalMessages(it)) {
    const team = TEAM_OF[message.to];
    if (!team) continue;
    out.push({
      id: 'handover', team, label: HANDOVER_LABEL[team], message,
      deadlineKind: deadlineFor(it, team, rules), disabled: handoverBlocked(it, team, thresholds), sentAt: sentTo(team),
    });
  }
  // R6: the handbook check says the car goes to Dekra.
  if (it.rule_checks.some((r) => r.rule === 'R6' && r.status === 'action'))
    out.push({ id: 'handover', team: 'dekra', label: HANDOVER_LABEL.dekra, message: null, deadlineKind: null, disabled: null, sentAt: sentTo('dekra') });
  // I10: an Anspruchsschreiben is answered by Lena herself.
  const lawyer = it.deadlines.find((d) => d.kind === 'lawyer_response');
  if (lawyer) {
    // The reply goes to the sender of the letter the pipeline found the deadline in.
    const letter = it.timeline.find((e) => e.kind === 'message' && e.id === lawyer.message_id);
    out.push({ id: 'lawyer', recipient: letter?.kind === 'message' ? letter.sender : null });
  }
  // D-11: links found by one identifier.
  for (const claimId of it.unconfirmed_links) out.push({ id: 'link', claimId, decision: ws.links.get(claimId) ?? null });
  // R4: a merged case can be split when it is not the same damage.
  const split = ws.log.some((a) => a.type === 'split' && a.itemId === it.id);
  if (it.duplicate_claim_ids.length && !split) out.push({ id: 'split', claims: it.duplicate_claim_ids });
  // A call counts as the reply (D-9); suggested where the customer asked for one or is vulnerable.
  out.push({ id: 'log_call', suggested: it.signals.callback_requested || Boolean(it.signals.vulnerable) });

  const state = ws.states.get(it.id)?.state ?? 'open';
  if (state === 'closed' || state === 'on_hold' || state === 'handled') out.push({ id: 'reopen' });
  if (state !== 'closed') {
    if (step === 'no_action' && state !== 'handled') out.push({ id: 'checked' });
    if (state !== 'on_hold') out.push({ id: 'hold' });
    if (!hasOpenDeadline || it.actions.some((a) => a.type === 'close')) out.push({ id: 'close' });
  }
  return out;
}
