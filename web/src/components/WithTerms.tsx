/**
 * Text from the data with every German term of the handbook glossary marked and explained (G2): "Haftpflicht,
 * mobility no" shows "Haftpflicht" with its meaning on hover and focus.
 */
import { Fragment, useMemo } from 'react';
import { useData } from '../data/context';
import { Term } from './Term';

/** One regular expression for all glossary terms, longest first so "Hausratversicherung" wins over "Hausrat". */
function termPattern(terms: string[]): RegExp | null {
  if (!terms.length) return null;
  const escaped = [...terms].sort((a, b) => b.length - a.length).map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  return new RegExp(`\\b(${escaped.join('|')})\\b`, 'g');
}

export function WithTerms({ text }: { text: string }) {
  const { glossary } = useData();
  const pattern = useMemo(() => termPattern([...glossary.keys()]), [glossary]);
  if (!pattern) return <>{text}</>;
  const parts = text.split(pattern);
  return (
    <>
      {parts.map((part, i) =>
        i % 2 === 1 ? <Term key={i} term={part} /> : <Fragment key={i}>{part}</Fragment>,
      )}
    </>
  );
}
