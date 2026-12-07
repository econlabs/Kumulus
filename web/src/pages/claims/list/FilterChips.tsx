/**
 * The active filters as removable chips, with "Clear all" (10.4). Removing one changes the URL, so the browser's back
 * button brings it back.
 */
import { X } from 'lucide-react';
import { useSearchParams } from 'react-router';
import { useData } from '../../../data/context';
import { TAG_FILTERS, hasFilters, type ClaimFilters } from '../../../domain/filters';
import { ROW_STATUS_LABELS } from '../../../domain/caseState';
import { formatDueShort, formatTime } from '../../../domain/time';
import { channelLabel } from '../../../copy/channels';
import { flagName } from '../../../copy/flags';
import styles from './FilterChips.module.css';

export function FilterChips({ filters, shown, total, now }: { filters: ClaimFilters; shown: number; total: number; now: number }) {
  const { plan, data } = useData();
  const [params, setParams] = useSearchParams();
  if (!hasFilters(filters)) return null;

  const remove = (key: string, value?: string) => {
    const next = new URLSearchParams(params);
    if (value === undefined) next.delete(key);
    else {
      const rest = next.getAll(key).flatMap((v) => v.split(',')).filter((v) => v && v !== value);
      next.delete(key);
      rest.forEach((v) => next.append(key, v));
    }
    setParams(next);
  };
  const chips: { key: string; value?: string; label: string }[] = [];
  if (filters.step) chips.push({ key: 'step', label: `Step ${plan.find((s) => s.id === filters.step)?.n ?? ''} ${plan.find((s) => s.id === filters.step)?.title ?? filters.step}` });
  filters.tags.forEach((t) => chips.push({ key: 'tag', value: t, label: TAG_FILTERS[t]?.label ?? t }));
  filters.status.forEach((s) => chips.push({ key: 'status', value: s, label: ROW_STATUS_LABELS[s] ?? s }));
  filters.channel.forEach((c) => chips.push({ key: 'channel', value: c, label: channelLabel(c) }));
  filters.coverage.forEach((c) => chips.push({ key: 'coverage', value: c, label: c }));
  filters.district.forEach((d) => chips.push({ key: 'district', value: d, label: d }));
  if (filters.place) chips.push({ key: 'place', label: filters.place });
  if (filters.flag) chips.push({ key: 'flag', label: `AI draft: ${flagName(filters.flag, data.rules.checks)}` });
  if (filters.due)
    chips.push({
      key: 'due',
      label:
        filters.due === 'overdue'
          ? 'Overdue'
          : filters.due === 'next_24h'
            ? 'Due within 24 h'
            : `Due ${formatDueShort(filters.due.from, now)}–${formatTime(filters.due.to)}`,
    });
  if (filters.search.trim()) chips.push({ key: 'q', label: `"${filters.search.trim()}"` });

  return (
    <div className={styles.chips} aria-label="Active filters">
      <span className={styles.count}>
        {shown} of {total} work items
      </span>
      {chips.map((c) => (
        <button key={`${c.key}-${c.value ?? ''}`} type="button" className={styles.chip} onClick={() => remove(c.key, c.value)} aria-label={`Remove filter ${c.label}`}>
          {c.label}
          <X size={12} strokeWidth={2} aria-hidden="true" />
        </button>
      ))}
      <button type="button" className={styles.clear} onClick={() => setParams(new URLSearchParams())}>
        Clear all
      </button>
    </div>
  );
}
