/**
 * The options of the evidence charts on How it works (SPEC 16.1, 17.4): chart b, storm intake per hour (stacked
 * columns, the four channel colours in fixed order, with a legend); chart c, where the claims go (Sankey, neutral
 * links, step nodes in one colour); chart d, why the AI drafts are blocked (ranked bars, one hue).
 */
import './register';
import type { EChartsCoreOption } from '../../../charts/echarts';
import type { ChartTokens } from '../../../charts/tokens';
import { token } from '../../../charts/tokens';
import { INTAKE_CHANNELS, type FlagBar, type IntakePerHour, type QueueFlow } from '../../../domain/evidence';
import { formatTime } from '../../../domain/time';

/** The names of the intake channels, in the chart's fixed order. */
export const INTAKE_NAMES = { app: 'Kumulus app', voice: 'Voice agent', email: 'Email', whatsapp: 'WhatsApp' } as const;

/** Chart b. */
export function intakeOption(b: IntakePerHour, t: ChartTokens): EChartsCoreOption {
  const colours = { app: token('--cat-app'), voice: token('--cat-voice'), email: token('--cat-email'), whatsapp: token('--cat-whatsapp') };
  return {
    animation: false,
    aria: { enabled: true },
    textStyle: { fontFamily: t.sans, color: t.ink2 },
    legend: { top: 0, left: 0, icon: 'rect', itemWidth: 10, itemHeight: 10, textStyle: { color: t.ink2 } },
    grid: { top: 36, right: 8, bottom: 28, left: 36 },
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    xAxis: {
      type: 'category',
      data: b.hours.map((h) => formatTime(h)),
      axisLine: { lineStyle: { color: t.line } },
      axisTick: { show: false },
      axisLabel: { color: t.ink2, interval: 1 },
    },
    yAxis: { type: 'value', splitLine: { lineStyle: { color: t.line } }, axisLabel: { color: t.ink2 } },
    series: INTAKE_CHANNELS.map((c, i) => ({
      id: c,
      name: INTAKE_NAMES[c],
      type: 'bar',
      stack: 'intake',
      barMaxWidth: 28,
      data: b.byChannel[c],
      itemStyle: {
        color: colours[c],
        // a 1 px surface gap between stacked parts; the top part gets the rounded data end
        borderColor: t.surface,
        borderWidth: 1,
        borderRadius: i === INTAKE_CHANNELS.length - 1 ? [2, 2, 0, 0] : 0,
      },
    })),
  };
}

/** Chart c. */
export function flowOption(c: QueueFlow, t: ChartTokens): EChartsCoreOption {
  return {
    animation: false,
    aria: { enabled: true },
    textStyle: { fontFamily: t.sans, color: t.ink },
    tooltip: { trigger: 'item' },
    series: [
      {
        type: 'sankey',
        left: 0,
        right: 220,
        top: 8,
        bottom: 8,
        nodeWidth: 10,
        nodeGap: 8,
        draggable: false,
        layoutIterations: 0,
        emphasis: { focus: 'adjacency' },
        label: { color: t.ink, fontSize: 12 },
        lineStyle: { color: t.line, opacity: 0.7, curveness: 0.5 },
        data: c.nodes.map((n) => ({
          name: n.id,
          value: n.value,
          itemStyle: { color: n.id === 'merged' ? t.neutral : n.step ? t.ink2 : t.ink, borderWidth: 0 },
          label: { formatter: n.step ? `${n.label}  ${n.value}` : n.label },
        })),
        links: c.links,
      },
    ],
  };
}

/** Chart d; `names` gives a flag's short name. */
export function flagsOption(bars: FlagBar[], other: number, names: (id: string) => string, t: ChartTokens): EChartsCoreOption {
  // The rule in brackets where it is a handbook rule (R1 …, MOB) and the flag's name doesn't say it already.
  const label = (b: FlagBar) => {
    const name = names(b.id);
    return /^(R[1-7]|MOB)$/.test(b.rule) && !name.includes(`(${b.rule})`) ? `${name} (${b.rule})` : name;
  };
  const rows = [...bars.map((b) => ({ id: b.id, label: label(b), value: b.count })), ...(other ? [{ id: 'other', label: 'Other', value: other }] : [])].reverse();
  return {
    animation: false,
    aria: { enabled: true },
    textStyle: { fontFamily: t.sans, color: t.ink2 },
    grid: { top: 4, right: 40, bottom: 4, left: 300 },
    tooltip: { trigger: 'item' },
    xAxis: { type: 'value', show: false },
    yAxis: {
      type: 'category',
      data: rows.map((r) => r.label),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: t.ink, fontSize: 12, width: 290, overflow: 'truncate' },
    },
    series: [
      {
        id: 'flags',
        type: 'bar',
        barMaxWidth: 14,
        data: rows.map((r) => ({ value: r.value, flagId: r.id })),
        itemStyle: { color: token('--chart-single'), borderRadius: [0, 2, 2, 0] },
        label: { show: true, position: 'right', color: t.ink2, fontSize: 12 },
      },
    ],
  };
}
