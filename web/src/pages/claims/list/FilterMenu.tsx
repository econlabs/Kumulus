/**
 * The filter menu (10.4): status, tags, channel and coverage, each a set of checkboxes. Filters live in the URL, so
 * a filtered list can be linked and the browser's back button undoes a filter.
 */
import { Popover } from 'radix-ui';
import { ListFilter } from 'lucide-react';
import { useMemo } from 'react';
import { useSearchParams } from 'react-router';
import { useData } from '../../../data/context';
import { TAG_FILTERS } from '../../../domain/filters';
import { ROW_STATUS_LABELS } from '../../../domain/caseState';
import styles from './FilterMenu.module.css';

const CHANNELS = { app: 'Kumulus app', email: 'Email', whatsapp: 'WhatsApp', sms: 'SMS' };
const COVERS = { Teilkasko: 'Teilkasko', Vollkasko: 'Vollkasko', Haftpflicht: 'Haftpflicht' };

export function FilterMenu() {
  const { data } = useData();
  const [params, setParams] = useSearchParams();
  // Tags of the pipeline that the Overview's tiles don't already cover, most frequent first.
  const pipelineTags = useMemo(() => {
    const counts = new Map<string, number>();
    for (const it of data.work_items) for (const t of it.tags) counts.set(t, (counts.get(t) ?? 0) + 1);
    return [...counts].sort((a, b) => b[1] - a[1]).map(([t]) => t);
  }, [data]);

  const values = (key: string) => params.getAll(key).flatMap((v) => v.split(',')).filter(Boolean);
  const toggle = (key: string, value: string, on: boolean) => {
    const next = new URLSearchParams(params);
    const rest = values(key).filter((v) => v !== value);
    next.delete(key);
    [...rest, ...(on ? [value] : [])].forEach((v) => next.append(key, v));
    setParams(next);
  };
  const active = ['status', 'tag', 'channel', 'coverage'].reduce((n, k) => n + values(k).length, 0);

  const group = (key: string, title: string, options: Record<string, string>) => (
    <fieldset className={styles.group}>
      <legend>{title}</legend>
      {Object.entries(options).map(([value, label]) => (
        <label key={value}>
          <input type="checkbox" checked={values(key).includes(value)} onChange={(e) => toggle(key, value, e.target.checked)} />
          {label}
        </label>
      ))}
    </fieldset>
  );

  return (
    <Popover.Root>
      <Popover.Trigger className={styles.trigger}>
        <ListFilter size={15} strokeWidth={1.75} aria-hidden="true" />
        Filter{active ? ` (${active})` : ''}
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content className={styles.panel} align="start" sideOffset={6} collisionPadding={16}>
          <div className={styles.columns}>
            {group('status', 'Status', ROW_STATUS_LABELS)}
            {group('channel', 'Reply channel', CHANNELS)}
            {group('coverage', 'Cover', COVERS)}
          </div>
          {group('tag', 'Tags', {
            ...Object.fromEntries(Object.entries(TAG_FILTERS).map(([id, t]) => [id, t.label])),
            ...Object.fromEntries(pipelineTags.map((t) => [t, t])),
          })}
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}
