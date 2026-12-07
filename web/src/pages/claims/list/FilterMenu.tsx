/**
 * The filter menu (10.4): status, reply channel, cover, district and tags, each a set of checkboxes. Channel, cover
 * and district were grouping tabs until I26; they describe a case but don't change what Lena does, so they narrow
 * the list here instead. Filters live in the URL, so
 * a filtered list can be linked and the browser's back button undoes a filter.
 */
import { Popover } from 'radix-ui';
import { ListFilter } from 'lucide-react';
import { useMemo } from 'react';
import { useSearchParams } from 'react-router';
import { useData } from '../../../data/context';
import { TAG_FILTERS } from '../../../domain/filters';
import { districtOf } from '../../../domain/grouping';
import { ROW_STATUS_LABELS } from '../../../domain/caseState';
import { channelLabel } from '../../../copy/channels';
import { WithTerms } from '../../../components/WithTerms';
import styles from './FilterMenu.module.css';


export function FilterMenu() {
  const { data } = useData();
  const [params, setParams] = useSearchParams();
  // The options come from the data, most frequent first: the pipeline's tags, reply channels and covers.
  const options = useMemo(() => {
    const byCount = (values: string[]) => {
      const counts = new Map<string, number>();
      for (const v of values) if (v) counts.set(v, (counts.get(v) ?? 0) + 1);
      return [...counts].sort((a, b) => b[1] - a[1]).map(([v]) => v);
    };
    // A pipeline tag that one of the named tag filters already covers ("Needs the car (Wed 15.07.)") isn't listed twice.
    const labels = Object.values(TAG_FILTERS).map((f) => f.label);
    const covered = (tag: string) => labels.some((l) => tag === l || tag.startsWith(`${l} (`) || l.startsWith(`${tag} `));
    return {
      tags: byCount(data.work_items.flatMap((it) => it.tags)).filter((t) => !covered(t)),
      channels: byCount(data.work_items.map((it) => it.reply_channel)),
      covers: byCount(data.work_items.map((it) => it.coverage_check.coverage)),
      districts: byCount(data.work_items.map(districtOf)),
    };
  }, [data]);

  const values = (key: string) => params.getAll(key).flatMap((v) => v.split(',')).filter(Boolean);
  const toggle = (key: string, value: string, on: boolean) => {
    const next = new URLSearchParams(params);
    const rest = values(key).filter((v) => v !== value);
    next.delete(key);
    [...rest, ...(on ? [value] : [])].forEach((v) => next.append(key, v));
    setParams(next);
  };
  const active = ['status', 'tag', 'channel', 'coverage', 'district'].reduce((n, k) => n + values(k).length, 0);

  // One set of checkboxes; German terms in a label get their glossary tooltip.
  const group = (key: string, title: string, choices: [value: string, label: string][]) => (
    <fieldset className={styles.group}>
      <legend>{title}</legend>
      {choices.map(([value, label]) => (
        <label key={value}>
          <input type="checkbox" checked={values(key).includes(value)} onChange={(e) => toggle(key, value, e.target.checked)} />
          <span>
            <WithTerms text={label} />
          </span>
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
            {group('status', 'Status', Object.entries(ROW_STATUS_LABELS))}
            {group('channel', 'Reply channel', options.channels.map((c) => [c, channelLabel(c)]))}
            {group('coverage', 'Cover', options.covers.map((c) => [c, c]))}
          </div>
          {group('district', 'District', options.districts.map((d) => [d, d]))}
          {group('tag', 'Tags', [
            ...Object.entries(TAG_FILTERS).map(([id, t]): [string, string] => [id, t.label]),
            ...options.tags.map((t): [string, string] => [t, t]),
          ])}
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}
