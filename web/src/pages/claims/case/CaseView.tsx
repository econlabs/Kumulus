/**
 * The open case (SPEC 11), sticky on the right with its own scroll. It opens with what to do, not with the history
 * (I8): header with the status banner, the case summary, the handbook rules, the reply, the required actions; then
 * the history and the policy evidence one scroll away. Each part is a card of its own (Max, 7 Dec).
 */
import { useMemo } from 'react';
import { useData } from '../../../data/context';
import { useDb } from '../../../db/context';
import { useClock } from '../../../state/useClock';
import type { WorkItem } from '../../../domain/types';
import { deadlinesMet, nextOpenDue, workStatus } from '../../../domain/progress';
import { stepById } from '../../../domain/steps';
import { caseButtons, requiredActions } from '../../../domain/caseButtons';
import { replyNeeds } from '../../../domain/reply';
import { formatDueShort, toMin } from '../../../domain/time';
import type { RowInfo } from '../useClaimsList';
import type { Actions } from '../useActions';
import { CaseHeader } from './CaseHeader';
import { WhyHere } from './WhyHere';
import { RuleChecks } from './RuleChecks';
import { ReplyBox } from './ReplyBox';
import { ActionBar } from './ActionBar';
import { History } from './History';
import { PolicyEvidence } from './PolicyEvidence';
import styles from './CaseView.module.css';

interface CaseViewProps {
  it: WorkItem;
  row: RowInfo;
  actions: Actions;
  /** Open the next case of the group (after an action that finishes this one, I8). */
  onDone(): void;
}

export function CaseView({ it, row, actions, onDone }: CaseViewProps) {
  const { data, plan } = useData();
  const { workspace, info } = useDb();
  const clock = useClock();
  const isMet = useMemo(() => deadlinesMet(workspace, data.rules.workspace, clock), [workspace, data, clock]);
  const nextDue = nextOpenDue(it, isMet);
  const nextKind = it.deadlines.find((d) => !isMet(it.id, d.kind) && toMin(d.due_at) === nextDue)?.kind ?? null;
  const status = workStatus(it, workspace, clock, isMet);
  const buttons = caseButtons({
    it, ws: workspace, step: row.step, hasOpenDeadline: nextDue !== null, rules: data.rules.workspace, thresholds: data.rules.thresholds,
  });

  // What the status rests on (the same function as the list's status) and the required actions still open.
  const needs = replyNeeds(it, row.reply, row.flags);
  const reasons = row.excluded && !row.done ? ['You took this reply out of the batch: read it on its own.', ...needs.reasons] : needs.reasons;
  const alsoRequired = requiredActions(it, workspace, buttons).filter((a) => !a.done).map((a) => a.label);

  // I18: a message that came in after Lena's last action on the case opens it again.
  const lastAction = Math.max(-Infinity, ...workspace.log.filter((a) => a.itemId === it.id).map((a) => a.at));
  const lastInbound = Math.max(-Infinity, ...it.timeline.filter((e) => e.kind === 'message' && e.direction === 'inbound').map((e) => toMin(e.at)));
  const newMessage = Number.isFinite(lastAction) && lastInbound > lastAction;

  return (
    <article className={styles.case} aria-labelledby="case-title">
      <CaseHeader it={it} row={row} workStatus={status} now={clock.now} nextKind={nextKind} reasons={reasons} alsoRequired={alsoRequired} />
      {newMessage && <p className={styles.notice}>New message after your last action ({formatDueShort(lastInbound, clock.now)}): the case is open again.</p>}
      <WhyHere it={it} step={stepById(plan, row.step)} />
      <RuleChecks it={it} />
      <ReplyBox it={it} ws={workspace} now={clock.now} readOnly={info.readOnly} actions={actions} onSent={onDone} />
      <ActionBar it={it} ws={workspace} buttons={buttons} clock={clock} isMet={isMet} readOnly={info.readOnly} actions={actions} onDone={onDone} />
      <History it={it} ws={workspace} now={clock.now} />
      <PolicyEvidence it={it} />
    </article>
  );
}
