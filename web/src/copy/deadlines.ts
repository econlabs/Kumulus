/**
 * Short names of the deadline kinds, for the places where the pipeline's full title doesn't fit: the deadline bar,
 * the timeline's diamonds and the "hard deadlines today" tile. A German term carries its glossary entry.
 */
import type { DeadlineKind } from '../domain/types';

export const DEADLINE_NAMES: Record<DeadlineKind, { label: string; term?: string }> = {
  reply_sla: { label: 'First reply (R7)' },
  repair_approval: { label: 'Reparaturfreigabe', term: 'Reparaturfreigabe' },
  personenschaden_handover: { label: 'Personenschaden handover', term: 'Personenschaden' },
  rental_limit: { label: 'Rental extension' },
  lawyer_response: { label: 'Lawyer letter', term: 'Anspruchsschreiben' },
  payout_promise: { label: 'Promised payout' },
  text_deadline: { label: 'Deadline in a text (check it)' },
};

/** The short name of a deadline kind (the kind itself if the data brings a new one). */
export const deadlineName = (kind: string): string => DEADLINE_NAMES[kind as DeadlineKind]?.label ?? kind.replaceAll('_', ' ');
