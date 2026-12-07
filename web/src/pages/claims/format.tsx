/**
 * Small pieces of the Claims pane that several components share: status and channel icons, the link chip, the
 * reply's provenance, and rule badges taken from the pipeline's reason texts.
 */
import { Check, CircleCheck, Mail, MessageCircle, MessageSquare, OctagonAlert, Smartphone, TriangleAlert } from 'lucide-react';
import type { ReplyChannel, SuggestedMessage, WorkItem } from '../../domain/types';
import { ROW_STATUS_LABELS, type RowStatus } from '../../domain/caseState';
import { openSlotCount } from '../../domain/placeholders';
import styles from './format.module.css';

const STATUS_ICON = { needs_you: TriangleAlert, ready: CircleCheck, blocked: OctagonAlert, done: Check } as const;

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

const CHANNEL = {
  app: { Icon: Smartphone, label: 'Kumulus app' },
  email: { Icon: Mail, label: 'Email' },
  whatsapp: { Icon: MessageCircle, label: 'WhatsApp' },
  sms: { Icon: MessageSquare, label: 'SMS' },
} as const;

/** The reply channel as an icon with its name for screen readers and on hover. */
export function ChannelIcon({ channel }: { channel: ReplyChannel }) {
  const c = CHANNEL[channel] ?? CHANNEL.app;
  return (
    <span className={styles.channel} title={c.label}>
      <c.Icon size={15} strokeWidth={1.75} aria-hidden="true" />
      <span className="visually-hidden">{c.label}</span>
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

/** Where the prepared reply comes from, and how many parts Lena still has to fill in. */
export function replyLabel(msg: SuggestedMessage | null, edited: boolean): string | null {
  if (!msg) return null;
  const origin = edited ? 'Edited' : msg.origin === 'claude' ? 'Claude' : msg.origin === 'resend_of_lena_message' ? "Lena's text" : 'Template';
  const open = openSlotCount(msg.text);
  return open ? `${origin} · ${open} to fill` : origin;
}

/** Rule ids named in a reason ("(R5)", "(D-11)", "(MOB)"), for badges. */
export function rulesIn(text: string): string[] {
  return [...new Set([...text.matchAll(/\b(R[1-7]|MOB|D-\d+|I\d+)\b/g)].map((m) => m[1]!))];
}

/** A small rule badge. */
export function RuleBadge({ rule }: { rule: string }) {
  return <span className={styles.rule}>{rule}</span>;
}
