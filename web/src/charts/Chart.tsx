/**
 * A thin React wrapper around ECharts (SPEC A8): SVG renderer, resizes with its box, replaces the option on every
 * change, and passes clicks on marks to the caller (a click opens Claims filtered to that mark, I7).
 */
import { useEffect, useRef } from 'react';
import { echarts, type EChartsCoreOption } from './echarts';

export interface ChartClick {
  seriesId?: string;
  dataIndex: number;
  data: unknown;
}

interface ChartProps {
  option: EChartsCoreOption;
  height: number;
  /** What the chart shows, for screen readers (the table view carries the numbers). */
  title: string;
  onClick?: (e: ChartClick) => void;
}

export function Chart({ option, height, title, onClick }: ChartProps) {
  const el = useRef<HTMLDivElement>(null);
  const chart = useRef<ReturnType<typeof echarts.init> | null>(null);
  const clickRef = useRef(onClick);

  useEffect(() => {
    clickRef.current = onClick;
  });

  useEffect(() => {
    const node = el.current;
    if (!node) return;
    const instance = echarts.init(node, undefined, { renderer: 'svg' });
    chart.current = instance;
    instance.on('click', (e) => clickRef.current?.({ seriesId: e.seriesId ?? undefined, dataIndex: e.dataIndex, data: e.data }));
    const ro = new ResizeObserver(() => instance.resize());
    ro.observe(node);
    return () => {
      ro.disconnect();
      instance.dispose();
      chart.current = null;
    };
  }, []);

  useEffect(() => {
    chart.current?.setOption(option, { notMerge: true });
  }, [option]);

  return (
    <figure style={{ margin: 0 }} aria-label={title}>
      <div ref={el} style={{ height, width: '100%' }} />
    </figure>
  );
}
