/**
 * The parts of a reply only Lena can write ([[LENA: …]] slots, SPEC 11.1, P4), one card each (Max, 7 Dec: "make it
 * clear what to do"). A card shows the customer's question in their words, a note on what to decide, and the
 * pipeline's suggested answer already in the field: Lena takes it over with one click or writes her own. Her words
 * replace the slot in the reply and are checked like the rest of it.
 */
import { useState } from 'react';
import { PenLine } from 'lucide-react';
import { slotParts, type Slot } from '../../../domain/placeholders';
import { Button } from '../../../components/Button';
import { WithTerms } from '../../../components/WithTerms';
import styles from './InputRequired.module.css';

interface Props {
  slots: Slot[];
  /** Question types by id, for the card's title. */
  labels: Record<string, string>;
  /** Put Lena's words into the reply in place of this slot. */
  onFill(slot: Slot, value: string): void;
}

export function InputRequired({ slots, labels, onFill }: Props) {
  if (slots.length === 0) return null;
  const n = slots.length;
  return (
    <div className={styles.box}>
      <h4 className={styles.title}>
        <PenLine size={20} aria-hidden="true" /> Your input is required ({n})
      </h4>
      <p className={styles.lead}>
        The handbook leaves {n === 1 ? 'one part' : `${n} parts`} of this reply to you, marked [[LENA …]] in the text
        above. Take the suggested answer or write your own, then put it into the reply.
      </p>
      {slots.map((s, i) => (
        // Keyed by question type and its occurrence, not by position: filling one part shifts the others in the text,
        // and a card Lena is editing must keep her words.
        <SlotCard key={`${s.key ?? 'slot'}-${slots.slice(0, i).filter((x) => x.key === s.key).length}`} slot={s} index={i} title={s.key ? (labels[s.key] ?? s.key) : 'Your decision'} onFill={onFill} />
      ))}
    </div>
  );
}

/** One slot: question, note, the field with the suggestion in it, and the button that puts it into the reply. */
function SlotCard({ slot, index, title, onFill }: { slot: Slot; index: number; title: string; onFill: Props['onFill'] }) {
  const parts = slotParts(slot.prompt);
  const [value, setValue] = useState(parts.suggestion ?? '');
  const id = `slot-${index}`;
  return (
    <div className={styles.card}>
      <p className={styles.cardTitle}>{title}</p>
      {parts.asked && (
        <blockquote className={styles.asked}>
          <span className={styles.askedLabel}>The customer asked</span>“{parts.asked}”
        </blockquote>
      )}
      {parts.note && (
        <p className={styles.note}>
          <WithTerms text={parts.note} />
        </p>
      )}
      <label className={styles.fieldLabel} htmlFor={id}>
        {parts.suggestion ? 'Suggested answer: take it over or change it' : 'Your answer, as the customer will read it'}
      </label>
      <textarea id={id} className={styles.field} rows={3} value={value} onChange={(e) => setValue(e.target.value)} />
      <div className={styles.row}>
        <Button variant="primary" disabled={!value.trim()} onClick={() => onFill(slot, value.trim())}>
          Put into the reply
        </Button>
      </div>
    </div>
  );
}
