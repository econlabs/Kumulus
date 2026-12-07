/**
 * The open case (SPEC 11), sticky on the right with its own scroll. It is ordered like the work, not like a report
 * (I8, I31): the head with the status, then what goes out, numbered in the order to do it (the required actions, then
 * the reply to the customer), then "If needed"; and the evidence: why the case is here, the handbook rules, the history
 * and the policy. Each part is a card of its own (Max, 7 Dec: keep the boxes).
 *
 * The case uses the pane's width (Max, 7 Dec: "use the space"): from WIDE_CASE_PX the work and the evidence stand side
 * by side under the head, with why-it's-here and the handbook rules open; narrower, the evidence follows the work,
 * folded to one line each.
 */
import { useEffect, useMemo, useRef, useState } from 'react';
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

/** From this width of the case pane the work and the evidence stand in two columns (2560 and 1920 px screens). */
export const WIDE_CASE_PX = 1100;

/** True while the element is at least `px` wide (follows the split handle and the window). */
function useWide(px: number) {
  const ref = useRef<HTMLElement>(null);
  const [wide, setWide] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const observer = new ResizeObserver(([entry]) => setWide((entry?.contentRect.width ?? 0) >= px));
    observer.observe(el);
    return () => observer.disconnect();
  }, [px]);
  return { ref, wide };
}

interface CaseViewProps {
  it: WorkItem;
  row: RowInfo;
  actions: Actions;
  /** Open the next case of the group (after an action that finishes this one, I8). */
  onDone(): void;
}

export function CaseView({ it, row, actions, onDone }: CaseViewProps) {
  const { ref, wide } = useWide(WIDE_CASE_PX);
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
  // The required actions are numbered 1..n; the reply to the customer follows as n + 1.
  const required = requiredActions(it, workspace, buttons);
  const openRequired = required.filter((a) => !a.done).length;

  // I18: a message that came in after Lena's last action on the case opens it again.
  const lastAction = Math.max(-Infinity, ...workspace.log.filter((a) => a.itemId === it.id).map((a) => a.at));
  const lastInbound = Math.max(-Infinity, ...it.timeline.filter((e) => e.kind === 'message' && e.direction === 'inbound').map((e) => toMin(e.at)));
  const newMessage = Number.isFinite(lastAction) && lastInbound > lastAction;

  return (
    <article ref={ref} className={`${styles.case} ${wide ? styles.wide : ''}`} aria-labelledby="case-title">
      <CaseHeader it={it} row={row} workStatus={status} now={clock.now} nextKind={nextKind} reasons={reasons} openRequired={openRequired} />
      {newMessage && <p className={styles.notice}>New message after your last action ({formatDueShort(lastInbound, clock.now)}): the case is open again.</p>}
      <div className={styles.columns}>
        <div className={styles.column}>
          {required.length > 0 && (
            <ActionBar part="required" it={it} ws={workspace} buttons={buttons} clock={clock} isMet={isMet} readOnly={info.readOnly} actions={actions} onDone={onDone} />
          )}
          <ReplyBox it={it} ws={workspace} now={clock.now} readOnly={info.readOnly} actions={actions} onSent={onDone} step={required.length ? required.length + 1 : null} />
          <ActionBar part="optional" it={it} ws={workspace} buttons={buttons} clock={clock} isMet={isMet} readOnly={info.readOnly} actions={actions} onDone={onDone} />
        </div>
        <div className={styles.column} aria-label="Evidence">
          <WhyHere it={it} step={stepById(plan, row.step)} defaultOpen={wide} />
          <RuleChecks it={it} defaultOpen={wide} />
          <History it={it} ws={workspace} now={clock.now} />
          <PolicyEvidence it={it} />
        </div>
      </div>
    </article>
  );
}
