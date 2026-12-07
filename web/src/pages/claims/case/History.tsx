/**
 * The history of the case (11.1, 5): messages, calls and AI drafts from the export, and what Lena sent from this
 * app, in time order. Inbound on the left, outbound on the right. Under every inbound text, one line says what the
 * AI read in it (P17), or that it wasn't read and Lena should read it herself. Evidence, so it folds under the work
 * (I31); folded it counts the messages and calls and names the last one's time.
 */
import { useState } from 'react';
import type { CallEvent, MessageEvent, Reading, WorkItem } from '../../../domain/types';
import type { WorkspaceView } from '../../../domain/workspace';
import { formatDueShort, toMin } from '../../../domain/time';
import { TEAM_NAME, type Team } from '../../../domain/caseButtons';
import { Fold } from './Fold';
import styles from './History.module.css';

type Entry =
  | { kind: 'message'; at: number; e: MessageEvent }
  | { kind: 'call'; at: number; e: CallEvent }
  | { kind: 'lena'; at: number; id: string; channel: string; to: string; body: string }
  | { kind: 'handover'; at: number; id: string; team: string; body: string };

/** "AI read: glass broken, 'Crack across the windscreen.'" from the reading's parameters. */
function readingLine(r: Reading | undefined): { text: string; warn: boolean } {
  if (!r) return { text: '', warn: false };
  if (r.status !== 'read') return { text: `Not read by the AI${r.problem ? ` (${r.problem})` : ''}: read it yourself.`, warn: true };
  const found = Object.entries(r.params ?? {})
    .filter(([k, v]) => k !== 'questions' && v && typeof v === 'object' && 'quote' in v)
    .map(([k, v]) => `${k.replaceAll('_', ' ')} ${(v as { value: string }).value}: “${(v as { quote: string }).quote}”`);
  const questions = (r.params?.questions ?? []).map((q) => `question (${q.type.replaceAll('_', ' ')}): “${q.quote}”`);
  const all = [...found, ...questions];
  return { text: all.length ? `AI read: ${all.join('; ')}` : 'AI read: nothing that needs attention.', warn: false };
}

export function History({ it, ws, now }: { it: WorkItem; ws: WorkspaceView; now: number }) {
  const [open, setOpen] = useState<string | null>(null);
  const entries: Entry[] = [
    ...it.timeline.filter((e): e is MessageEvent => e.kind === 'message').map((e) => ({ kind: 'message' as const, at: toMin(e.at), e })),
    ...it.timeline.filter((e): e is CallEvent => e.kind === 'call').map((e) => ({ kind: 'call' as const, at: toMin(e.at), e })),
    ...ws.messages.filter((m) => m.itemId === it.id && m.at <= now).map((m) => ({ kind: 'lena' as const, at: m.at, id: m.id, channel: m.channel, to: m.toParty, body: m.body })),
    ...ws.handovers.filter((h) => h.itemId === it.id && h.at <= now).map((h) => ({ kind: 'handover' as const, at: h.at, id: h.id, team: h.toTeam, body: h.body })),
  ].sort((a, b) => a.at - b.at);

  const calls = entries.filter((x) => x.kind === 'call').length;
  const messages = entries.length - calls;
  const last = entries.at(-1);
  const summary = [
    `${messages} message${messages === 1 ? '' : 's'}`,
    calls ? `${calls} call${calls === 1 ? '' : 's'}` : null,
    last ? `last ${formatDueShort(last.at, now)}` : null,
  ].filter(Boolean).join(' · ');

  return (
    <Fold id="history" title="History" summary={summary}>
      <ol className={styles.list}>
        {entries.map((x) => {
          if (x.kind === 'message') {
            const r = x.e.direction === 'inbound' ? readingLine(x.e.reading) : null;
            return (
              <li key={x.e.id} className={x.e.direction === 'inbound' ? styles.inbound : styles.outbound}>
                <p className={styles.meta}>
                  {x.e.direction === 'inbound' ? x.e.author || x.e.sender : x.e.author} · {x.e.channel} · {formatDueShort(x.at, now)}
                  {x.e.read_at && x.e.direction === 'outbound' ? ' · read' : ''}
                  {x.e.linked_by_tool ? ' · linked by the tool' : ''}
                </p>
                {x.e.subject && <p className={styles.subject}>{x.e.subject}</p>}
                <p className={styles.body}>{x.e.body}</p>
                {x.e.attachments.length > 0 && <p className={styles.att}>Attachments: {x.e.attachments.map((a) => a.name).join(', ')}</p>}
                {r?.text && <p className={r.warn ? styles.unread : styles.reading}>{r.text}</p>}
              </li>
            );
          }
          if (x.kind === 'call') {
            const r = readingLine(x.e.reading);
            return (
              <li key={x.e.id} className={styles.inbound}>
                <p className={styles.meta}>
                  Call from {x.e.caller_phone} · {Math.round(x.e.duration_s / 60)} min · {formatDueShort(x.at, now)}
                </p>
                <p className={styles.body}>
                  Captured: {x.e.captured.name}, {x.e.captured.plate}, {x.e.captured.location}. {x.e.captured.damage}
                </p>
                <button type="button" className={styles.more} onClick={() => setOpen(open === x.e.id ? null : x.e.id)} aria-expanded={open === x.e.id}>
                  {open === x.e.id ? 'Hide the transcript' : 'Show the transcript'}
                </button>
                {open === x.e.id && (
                  <ol className={styles.transcript}>
                    {x.e.transcript.map((t, i) => (
                      <li key={i}>
                        <strong>{t.speaker}:</strong> {t.text}
                      </li>
                    ))}
                  </ol>
                )}
                {r.text && <p className={r.warn ? styles.unread : styles.reading}>{r.text}</p>}
              </li>
            );
          }
          return (
            <li key={x.id} className={`${styles.outbound} ${styles.lena}`}>
              <p className={styles.meta}>
                {x.kind === 'lena'
                  ? `Sent by Lena (simulated) · ${x.channel === 'call' ? 'call logged' : x.channel} · to ${x.to}`
                  : `Sent by Lena (simulated) · to ${TEAM_NAME[x.team as Team] ?? x.team}`}{' '}
                · {formatDueShort(x.at, now)}
              </p>
              {x.body && <p className={styles.body}>{x.body}</p>}
            </li>
          );
        })}
      </ol>
    </Fold>
  );
}
