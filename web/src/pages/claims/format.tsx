/**
 * Small pieces of the Claims pane that several components share: status and channel icons, the link chip, the
 * reply's provenance, and rule badges taken from the pipeline's reason texts.
 */
import { Check, CircleCheck, Mail, MessageCircle, MessageSquare, OctagonAlert, Smartphone, TriangleAlert } from 'lucide-react';
import type { ReplyChannel, WorkItem } from '../../domain/types';
import type { CurrentReply } from '../../domain/reply';
import { ROW_STATUS_LABELS, type RowStatus } from '../../domain/caseState';
import { openSlotCount } from '../../domain/placeholders';
import { channelLabel } from '../../copy/channels';
import styles from './format.module.css';

export const STATUS_ICON = { needs_you: TriangleAlert, ready: CircleCheck, blocked: OctagonAlert, done: Check } as const;

/** Status with icon and label (never colour alone, 17.3). */
export function StatusLabel({ status, compact = false }: { status: RowStatus; compact?: boolean }) {
  const Icon = STATUS_ICON[status];
  return (
    <span className={`${styles.status} ${styles[status]}`} title={ROW_STATUS_LABELS[status]}>
      <Icon size={14} strokeWidth={2} aria-hidden="true" />
      {compact ? <span className="visually-hidden">{ROW_STATUS_LABELS[status]}</span> : ROW_STATUS_LABELS[status]}
    </span>
  );
}

const CHANNEL_ICON = { app: Smartphone, email: Mail, whatsapp: MessageCircle, sms: MessageSquare } as const;

/** The reply channel as an icon with its name for screen readers and on hover. */
export function ChannelIcon({ channel }: { channel: ReplyChannel }) {
  const Icon = CHANNEL_ICON[channel] ?? Smartphone;
  const label = channelLabel(channel);
  return (
    <span className={styles.channel} title={label}>
      <Icon size={15} strokeWidth={1.75} aria-hidden="true" />
      <span className="visually-hidden">{label}</span>
    </span>
  );
}

/** "Export", "Tool, high 10", "Tool, medium 4", "No policy" (P12). */
export function linkLabel(it: WorkItem): { text: string; tone: 'plain' | 'attention' } {
  const m = it.policy_matches[it.master_claim_id];
  if (!m || m.method === 'unresolved' || !m.policy_id) return { text: 'No policy', tone: 'attention' };
  if (m.method === 'export') return { text: 'Export', tone: 'plain' };
  return { text: `Tool, ${m.confidence} ${m.score}`, tone: m.confidence === 'high' ? 'plain' : 'attention' };
}

/** Where the reply comes from (with "+ answer" once an approved answer filled a slot) and what is left to fill in. */
export function replyLabel(reply: CurrentReply): string | null {
  const { msg, source, text } = reply;
  if (!msg && source !== 'lena') return null;
  const origin =
    source === 'lena' ? 'Edited' : msg?.origin === 'claude' ? 'Claude' : msg?.origin === 'resend_of_lena_message' ? "Lena's text" : 'Template';
  const label = source === 'answers' ? `${origin} + answer` : origin;
  const open = openSlotCount(text);
  return open ? `${label} · ${open} to fill` : label;
}

/** Rule ids named in a reason ("(R5)", "(D-11)", "(MOB)"), for badges. */
export function rulesIn(text: string): string[] {
  return [...new Set([...text.matchAll(/\b(R[1-7]|MOB|D-\d+|I\d+)\b/g)].map((m) => m[1]!))];
}

/** A small rule badge. */
export function RuleBadge({ rule }: { rule: string }) {
  return <span className={styles.rule}>{rule}</span>;
}
