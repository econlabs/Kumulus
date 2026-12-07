/**
 * The live check of the reply Lena is editing (14.4): the pipeline's checks ported to TypeScript, on her current
 * text, debounced. A data gate the pipeline set (LINK_UNCONFIRMED, D-11) stays until she confirms the link.
 */
import { useDeferredValue, useMemo } from 'react';
import { useData } from '../../../data/context';
import { checkText, contextFor, stripResendR1Flags } from '../../../domain/checks';
import type { Flag, SuggestedMessage, WorkItem } from '../../../domain/types';
import type { WorkspaceView } from '../../../domain/workspace';
import { applyingFlags } from '../../../domain/caseState';

export interface LiveCheck {
  flags: Flag[];
  blocking: Flag[];
  warnings: Flag[];
  state: 'ready' | 'needs_input' | 'blocked';
}

export function useLiveCheck(it: WorkItem, msg: SuggestedMessage | null, text: string, ws: WorkspaceView, now: number): LiveCheck {
  const { data } = useData();
  const deferred = useDeferredValue(text);
  return useMemo(() => {
    let live = deferred.trim()
      ? checkText(deferred, contextFor(data, it, it.master_claim_id, now), data.rules.checks, data.rules.intents)
      : [];
    // Same exemption as the pipeline: a resend quotes Lena's earlier wording, not a new cover promise.
    if (msg?.origin === 'resend_of_lena_message') live = stripResendR1Flags(live);
    const gates = applyingFlags((msg?.check?.flags ?? []).filter((f) => f.gate), it, ws);
    const flags = [...gates, ...live];
    const blocking = flags.filter((f) => f.severity === 'block');
    const warnings = flags.filter((f) => f.severity === 'warn');
    return { flags, blocking, warnings, state: blocking.length ? 'blocked' : warnings.length ? 'needs_input' : 'ready' };
  }, [data, it, msg, deferred, ws, now]);
}
