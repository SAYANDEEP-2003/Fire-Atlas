import { BarChart, LineChart, ScatterChart } from 'echarts/charts';
import { GridComponent, MarkAreaComponent, MarkLineComponent, TooltipComponent } from 'echarts/components';
import * as echarts from 'echarts/core';
import type { EChartsCoreOption } from 'echarts/core';
import { SVGRenderer } from 'echarts/renderers';
import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import { INK } from '../colors';

echarts.use([BarChart, LineChart, ScatterChart, GridComponent, MarkAreaComponent, MarkLineComponent, TooltipComponent, SVGRenderer]);

export const axis = {
  axisLine: { lineStyle: { color: INK.line } }, axisTick: { show: false },
  axisLabel: { color: INK.quiet, fontSize: 11 }, splitLine: { lineStyle: { color: INK.line, width: 1 } },
};
export const tooltip = {
  trigger: 'axis' as const, backgroundColor: '#1a2636', borderColor: '#35506a', borderWidth: 1, padding: [10, 12],
  textStyle: { color: INK.normal, fontSize: 12 }, axisPointer: { type: 'line' as const, lineStyle: { color: '#4f6b84', width: 1 } },
};
/** One line of a tooltip: a colour, a name and a number. */
export const tip = (color: string, label: string, value: string) =>
  `<div style="display:flex;gap:8px;align-items:center;line-height:1.7"><i style="width:8px;height:8px;border-radius:2px;background:${color}"></i><span style="flex:1">${label}</span><b style="color:${INK.strong};margin-left:14px">${value}</b></div>`;
export const tipHead = (text: string) => `<div style="color:${INK.strong};font-weight:600;margin-bottom:4px">${text}</div>`;

/** With `onPick`, a click or a tap anywhere above a place on the lower axis picks it, and so do the arrow keys and Enter. */
export default function Chart({ option, height, label, onPick, count = 0, say, stride = 1 }: {
  option: EChartsCoreOption; height: number; label: string; onPick?: (index: number) => void; count?: number; say?: (index: number) => string; stride?: number;
}) {
  const box = useRef<HTMLDivElement>(null);
  const chart = useRef<echarts.ECharts | null>(null);
  const pick = useRef(onPick), size = useRef(count);
  pick.current = onPick; size.current = count;
  const [at, setAt] = useState<number | null>(null);
  useEffect(() => {
    const instance = echarts.init(box.current!, null, { renderer: 'svg' });
    chart.current = instance;
    const under = (x: number, y: number) => {
      if (!instance.containPixel({ gridIndex: 0 }, [x, Math.min(y, instance.getHeight() - 30)]) && !instance.containPixel({ gridIndex: 0 }, [x, y])) return -1;
      const index = (instance.convertFromPixel({ gridIndex: 0 }, [x, y]) as number[])[0];
      return index >= 0 && index < size.current ? index : -1;
    };
    instance.getZr().on('click', event => { const index = pick.current ? under(event.offsetX, event.offsetY) : -1; if (index >= 0) pick.current!(index); });
    instance.getZr().on('mousemove', event => instance.getZr().setCursorStyle(pick.current && under(event.offsetX, event.offsetY) >= 0 ? 'pointer' : 'default'));
    const observer = new ResizeObserver(() => instance.resize());
    observer.observe(box.current!);
    return () => { observer.disconnect(); instance.dispose(); chart.current = null; };
  }, []);
  useEffect(() => {
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    chart.current?.setOption({ animation: !still, animationDuration: 350, textStyle: { fontFamily: 'inherit', fontWeight: 400 }, ...option }, true);
  }, [option]);
  const move = (event: KeyboardEvent) => {
    if (event.key === 'Enter' || event.key === ' ') { if (at !== null && at < count) { event.preventDefault(); onPick!(at); } return; }
    const step = ({ ArrowLeft: -stride, ArrowRight: stride } as Record<string, number>)[event.key];
    if (!step) return;
    event.preventDefault();
    const next = at === null ? 0 : Math.max(0, Math.min(count - 1, at + step));
    setAt(next); chart.current?.dispatchAction({ type: 'showTip', seriesIndex: 0, dataIndex: next });
  };
  return onPick ? <><div ref={box} className="chart is-open" style={{ height }} role="application" tabIndex={0} aria-label={`${label}. Arrow keys move, Enter opens.`} onKeyDown={move}
    onBlur={() => { setAt(null); chart.current?.dispatchAction({ type: 'hideTip' }); }} />
    <span className="sr-only" aria-live="polite">{at !== null && at < count ? say?.(at) : ''}</span></>
    : <div ref={box} className="chart" style={{ height }} role="img" aria-label={label} />;
}
