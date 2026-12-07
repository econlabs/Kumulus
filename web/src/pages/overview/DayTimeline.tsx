/**
 * Chart a, "Deadlines per hour" (SPEC 9.4): the most important chart. The morning looks calm, the evening isn't.
 * A column opens Claims filtered to the items due in that hour; a diamond opens its case. The table view lists
 * every hour with its counts.
 */
import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router';
import { Chart, type ChartClick } from '../../charts/Chart';
import { busiestStretch, dayTimelineOption, PARTS } from '../../charts/dayTimeline';
import { chartTokens } from '../../charts/tokens';
import { Panel } from '../../components/Panel';
import { TableToggle } from '../../components/TableToggle';
import type { Overview } from '../../state/useOverview';
import { formatDay, formatTime, fromMin } from '../../domain/time';
import styles from './DayTimeline.module.css';

export function DayTimeline({ o, now }: { o: Overview; now: number }) {
  const navigate = useNavigate();
  const [asTable, setAsTable] = useState(false);
  const { hours, marks, from, to } = o.timeline;
  const option = useMemo(() => dayTimelineOption(hours, marks, { from, to }, now, chartTokens()), [hours, marks, from, to, now]);
  const peak = busiestStretch(hours);

  const onClick = (e: ChartClick) => {
    if (e.seriesId === 'hard') {
      const mark = marks[e.dataIndex];
      if (mark) navigate(`/claims/${mark.itemId}`);
      return;
    }
    const hour = hours[e.dataIndex];
    if (hour) navigate(`/claims?due=${fromMin(hour.start)}..${fromMin(hour.start + 60)}`);
  };

  const title = `${peak.count} of ${peak.total} deadlines fall due between ${formatTime(peak.start)} and ${formatTime(peak.end)}`;
  return (
    <Panel
      label={`Deadlines per hour, ${formatDay(from)} ${formatTime(from)} to ${formatDay(to)} ${formatTime(to)}`}
      title={title}
      action={<TableToggle asTable={asTable} onToggle={() => setAsTable(!asTable)} />}
    >
      {asTable ? (
        <div className={styles.tableWrap}>
          <table className={`${styles.table} tabular`}>
            <thead>
              <tr>
                <th scope="col">Hour</th>
                {PARTS.map((p) => (
                  <th scope="col" key={p.key}>
                    {p.name}
                  </th>
                ))}
                <th scope="col">Hard deadlines</th>
              </tr>
            </thead>
            <tbody>
              {hours.map((h) => (
                <tr key={h.start}>
                  <th scope="row">
                    {formatTime(h.start)}–{formatTime(h.start + 60)}
                  </th>
                  <td>{h.inTime.length}</td>
                  <td>{h.open.length}</td>
                  <td>{h.missed.length}</td>
                  <td>
                    {marks
                      .filter((m) => m.due >= h.start && m.due < h.start + 60)
                      .map((m) => `${formatTime(m.due)} ${m.title}`)
                      .join('; ')}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <>
          <Chart option={option} height={150} title={title} onClick={onClick} />
          <ul className={styles.legend}>
            {PARTS.map((p) => (
              <li key={p.key}>
                <span className={styles.swatch} style={{ background: `var(--${p.token})` }} />
                {p.name}
              </li>
            ))}
            <li>
              <span className={styles.diamond} aria-hidden="true" />
              Hard deadline
            </li>
            <li>
              <span className={styles.now} aria-hidden="true" />
              Now, {formatTime(now)}
            </li>
          </ul>
        </>
      )}
    </Panel>
  );
}
