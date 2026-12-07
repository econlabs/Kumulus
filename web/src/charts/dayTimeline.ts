/**
 * The option of chart a, "Deadlines per hour" (SPEC 9.4): Lena's day from the start of work to the next morning.
 *
 * One column per hour, each work item counted once at its earliest deadline, stacked into answered in time (good),
 * open (neutral) and missed (critical). Hard deadlines are diamonds with their name; a copper line marks "now".
 * Times are wall-clock minutes shown as UTC (useUTC), so no viewer's time zone moves a deadline (7.3).
 */
import type { EChartsCoreOption } from './echarts';
import type { ChartTokens } from './tokens';
import type { HardMark, HourBucket } from '../domain/overview';
import { formatTime, type Minutes } from '../domain/time';
import { deadlineName } from '../copy/deadlines';

const MS = 60_000;

/** The three parts of a column, bottom to top. */
export const PARTS = [
  { key: 'inTime', name: 'Answered in time', token: 'good' },
  { key: 'open', name: 'Open', token: 'neutral' },
  { key: 'missed', name: 'Missed', token: 'critical' },
] as const;

/** Escape text from the data before it goes into a tooltip's HTML. */
function esc(text: string): string {
  return text.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

/** The finding the chart's title states: the busiest stretch of `span` hours. */
export function busiestStretch(hours: HourBucket[], span = 6): { start: Minutes; end: Minutes; count: number; total: number } {
  const counts = hours.map((h) => h.inTime.length + h.open.length + h.missed.length);
  const total = counts.reduce((a, b) => a + b, 0);
  let best = { start: hours[0]?.start ?? 0, count: -1 };
  for (let i = 0; i + span <= counts.length; i++) {
    const c = counts.slice(i, i + span).reduce((a, b) => a + b, 0);
    // On a tie the later stretch wins: the wave is where the deadlines are, not the quiet hour before it.
    if (c >= best.count) best = { start: hours[i]!.start, count: c };
  }
  return { start: best.start, end: best.start + span * 60, count: Math.max(best.count, 0), total };
}

export function dayTimelineOption(
  hours: HourBucket[],
  marks: HardMark[],
  range: { from: Minutes; to: Minutes },
  now: Minutes,
  t: ChartTokens,
): EChartsCoreOption {
  const counts = hours.map((h) => ({ inTime: h.inTime.length, open: h.open.length, missed: h.missed.length }));
  const max = Math.max(1, ...counts.map((c) => c.inTime + c.open + c.missed));
  // Three clean gridline steps with room above the tallest column for the hard-deadline band.
  const step = Math.max(1, Math.ceil((max * 1.35) / 3 / 5) * 5);
  const yMax = step * 3;
  // The top part of each column gets the rounded data end (2 px, 17.6); the others stay square.
  const topPart = counts.map((c) => (c.missed ? 'missed' : c.open ? 'open' : c.inTime ? 'inTime' : null));
  const markColor = { met: t.good, open: t.ink, missed: t.critical };

  return {
    useUTC: true,
    animation: false,
    textStyle: { fontFamily: t.sans, color: t.ink2 },
    aria: { enabled: true, decal: { show: false } },
    grid: { left: 40, right: 20, top: 36, bottom: 26 },
    xAxis: {
      type: 'time',
      min: range.from * MS,
      max: range.to * MS,
      minInterval: 2 * 60 * MS,
      maxInterval: 2 * 60 * MS,
      axisLine: { lineStyle: { color: t.line } },
      axisTick: { show: false },
      axisLabel: { color: t.ink2, fontSize: 11, formatter: (v: number) => formatTime(v / MS), hideOverlap: true },
      splitLine: { show: false },
    },
    yAxis: {
      type: 'value',
      max: yMax,
      interval: step,
      axisLabel: { color: t.ink2, fontSize: 11 },
      splitLine: { lineStyle: { color: t.line, width: 1, type: 'solid' } },
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(5, 17, 50, 0.05)' } },
      backgroundColor: t.surface,
      borderColor: t.ink3,
      borderWidth: 1,
      padding: [8, 12],
      textStyle: { color: t.ink, fontFamily: t.sans, fontSize: 13 },
      extraCssText: 'border-radius:0;box-shadow:none;',
      formatter: (params: { dataIndex: number; seriesType: string }[]) => {
        const i = params.find((p) => p.seriesType === 'bar')?.dataIndex ?? -1;
        const h = hours[i];
        const c = counts[i];
        if (!h || !c) return '';
        // Values lead, labels follow; series keyed with a short line, never a box (dataviz interaction rules).
        const rows = PARTS.map(
          (p) => `<div><span style="display:inline-block;width:10px;height:2px;margin:0 6px 3px 0;background:${t[p.token]}"></span>` +
            `<strong>${c[p.key]}</strong> ${p.name.toLowerCase()}</div>`,
        ).join('');
        const hard = marks
          .filter((m) => m.due >= h.start && m.due < h.start + 60)
          .map((m) => `<div style="margin-top:4px">◆ ${formatTime(m.due)} ${esc(m.title)} (${m.state})</div>`)
          .join('');
        return `<div style="margin-bottom:4px">${formatTime(h.start)}–${formatTime(h.start + 60)}</div>${rows}${hard}`;
      },
    },
    series: [
      ...PARTS.map((p) => ({
        id: p.key,
        name: p.name,
        type: 'bar',
        stack: 'due',
        barWidth: 18,
        data: hours.map((h, i) => ({
          value: [(h.start + 30) * MS, counts[i]![p.key]],
          itemStyle: { borderRadius: topPart[i] === p.key ? [2, 2, 0, 0] : 0 },
        })),
        itemStyle: { color: t[p.token], borderColor: t.surface, borderWidth: 1 },
        emphasis: { itemStyle: { opacity: 0.85 } },
      })),
      {
        // "Now": a copper line above everything else. Its time is in the legend, so no label crosses a deadline's name.
        id: 'now',
        name: 'Now',
        type: 'scatter',
        data: [],
        z: 10,
        silent: true,
        markLine: {
          silent: true,
          symbol: 'none',
          lineStyle: { color: t.accent, width: 2, type: 'solid' },
          label: { show: false },
          data: now >= range.from && now <= range.to ? [{ xAxis: now * MS }] : [],
        },
      },
      {
        id: 'hard',
        name: 'Hard deadlines',
        type: 'scatter',
        symbol: 'diamond',
        symbolSize: 14,
        z: 5,
        // The hard deadlines sit in one band above the columns, so their names never cross a column.
        data: marks.map((m) => {
          return {
            value: [m.due * MS, yMax * 0.86],
            itemId: m.itemId,
            itemStyle: { color: markColor[m.state], borderColor: t.surface, borderWidth: 2 },
            label: {
              show: true,
              position: 'top',
              distance: 4,
              formatter: `${formatTime(m.due)} ${deadlineName(m.kind)}`,
              color: t.ink,
              fontSize: 11,
              fontWeight: 600,
            },
          };
        }),
      },
    ],
  };
}
