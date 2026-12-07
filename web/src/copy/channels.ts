/** Names of the reply channels the export knows (`reply_channel`), for icons, the filter menu and the filter chips. */
import type { ReplyChannel } from '../domain/types';

export const CHANNEL_LABELS: Record<ReplyChannel, string> = {
  app: 'Kumulus app',
  email: 'Email',
  whatsapp: 'WhatsApp',
  sms: 'SMS',
};

/** The name of a channel; an unknown value is shown as it is. */
export const channelLabel = (channel: string): string => CHANNEL_LABELS[channel as ReplyChannel] ?? channel;
