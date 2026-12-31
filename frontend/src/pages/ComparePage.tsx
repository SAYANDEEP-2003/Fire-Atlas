import { useMemo, useState } from 'react';
import { useKept } from '../kept';
import { areaQuery, link, useApi, type Comparison } from '../api';
import { INK, SERIES } from '../colors';
import Chart, { axis, tip, tipHead, tooltip } from '../components/Chart';
import { VerdictText, YearStrip, headline } from '../components/Verdict';
import { Choice, Legend, Panel, Stat, Waiting } from '../components/ui';
import SideBySide, { type What } from '../components/SideBySide';
import { AreaPick, RegionPick } from '../components/Controls';
import Pick, { monthOptions, yearOptions } from '../components/Pick';
import { placeOf, type Place } from '../place';
import { MONTHS, SHORT_MONTHS, compact, number, signed } from '../format';
import type { PageProps } from './types';

const BAND = 'rgba(195,199,209,.16)';
/** A shaded range is drawn as an invisible line with a filled one stacked on it. */
const band = (low: (number | null)[], high: (number | null)[]) => [
  { type: 'line', stack: 'band', data: low, lineStyle: { opacity: 0 }, symbol: 'none', silent: true },
  { type: 'line', stack: 'band', data: high.map((value, i) => value == null || low[i] == null ? null : value - low[i]!), lineStyle: { opacity: 0 }, areaStyle: { color: BAND }, symbol: 'none', silent: true },
];

function AgainstUsual({ selection, version, status, states, sketch }: PageProps) {
  const last = status.regions.flatMap(region => Object.values(region.sensors).map(item => item!.last)).sort().reverse()[0];
  // It begins with the month in which the chosen dates end.
  const [chosen, setChosen] = useState<{ year: number; month: number } | null>(() => selection.end.slice(0, 7) < last.slice(0, 7) ? { year: Number(selection.end.slice(0, 4)), month: Number(selection.end.slice(5, 7)) } : null);
  // The area is the one of the other pages. The region inside it can be changed here.
  const [mine, setMine] = useState<Place>(() => placeOf(selection));
  const place = areaQuery({ ...selection, ...mine }, false);
  const resource = useApi<Comparison>(link('/compare', place + (chosen ? `&year=${chosen.year}&month=${chosen.month}` : '')), version);
  const data = resource.data;
  const base = { left: 8, right: 22, top: 16, bottom: 4, containLabel: true };
  const value = { type: 'value', ...axis, axisLine: { show: false }, axisLabel: { ...axis.axisLabel, formatter: (n: number) => compact(n) } };

  const historyOption = useMemo(() => {
    if (!data?.available) return {};
    const bars = [...data.history.filter(item => item.year < data.year), { year: data.year, value: data.value }, ...data.history.filter(item => item.year > data.year)];
    return {
      grid: { ...base, right: 60 }, tooltip: { ...tooltip, formatter: (items: { dataIndex: number }[]) => tipHead(`${MONTHS[data.month - 1]} ${bars[items[0].dataIndex].year}`) + tip(SERIES.harmonized, 'On one scale', number(bars[items[0].dataIndex].value)) },
      xAxis: { type: 'category', data: bars.map(item => item.year), ...axis, splitLine: { show: false } }, yAxis: value,
      series: [{ type: 'bar', barMaxWidth: 24, data: bars.map(item => ({ value: item.value, itemStyle: { color: item.year === data.year ? SERIES.harmonized : '#4c6379', borderRadius: [4, 4, 0, 0] } })),
        markLine: data.baseline ? { silent: true, symbol: 'none', animation: false, lineStyle: { color: INK.strong, type: 'solid', width: 1.2 }, label: { formatter: 'usual', color: INK.normal, fontSize: 11 }, data: [{ yAxis: data.baseline.median }] } : undefined }],
    };
  }, [data]);
  const seasonOption = useMemo(() => !data?.available ? {} : {
    grid: base, tooltip: { ...tooltip, formatter: (items: { dataIndex: number }[]) => {
      const row = data.months[items[0].dataIndex];
      return tipHead(MONTHS[row.month - 1]) + tip(SERIES.harmonized, String(data.year), number(row.current)) + tip(INK.normal, 'Usual', number(row.median)) + tip('#4c6379', 'Middle half', `${number(row.p25)} to ${number(row.p75)}`);
    } },
    xAxis: { type: 'category', data: SHORT_MONTHS, boundaryGap: false, ...axis, splitLine: { show: false } }, yAxis: value,
    series: [...band(data.months.map(row => row.p25 ?? null), data.months.map(row => row.p75 ?? null)),
      { type: 'line', data: data.months.map(row => row.median ?? null), symbol: 'none', lineStyle: { color: INK.normal, width: 2 }, itemStyle: { color: INK.normal } },
      { type: 'line', data: data.months.map(row => row.current), symbolSize: 8, symbol: 'circle', lineStyle: { color: SERIES.harmonized, width: 2 }, itemStyle: { color: SERIES.harmonized, borderColor: INK.panel, borderWidth: 2 } }],
  }, [data]);
  const runningOption = useMemo(() => !data?.available ? {} : {
    grid: base, tooltip: { ...tooltip, formatter: (items: { dataIndex: number }[]) => {
      const row = data.running[items[0].dataIndex];
      return tipHead(`By ${Number(row.day.slice(3))} ${MONTHS[Number(row.day.slice(0, 2)) - 1]}`) + tip(SERIES.harmonized, String(data.year), number(row.current)) + tip(INK.normal, 'Usual', number(row.median));
    } },
    xAxis: { type: 'category', data: data.running.map(row => row.day), boundaryGap: false, ...axis, splitLine: { show: false },
      axisLabel: { ...axis.axisLabel, hideOverlap: true, interval: (i: number, text: string) => i === 0 || Number(text.slice(3)) <= 5, formatter: (text: string) => SHORT_MONTHS[Number(text.slice(0, 2)) - 1] } }, yAxis: value,
    series: [...band(data.running.map(row => row.p25), data.running.map(row => row.p75)),
      { type: 'line', data: data.running.map(row => row.median), symbol: 'none', lineStyle: { color: INK.normal, width: 2 } },
      { type: 'line', data: data.running.map(row => row.current), symbol: 'none', lineStyle: { color: SERIES.harmonized, width: 2.4 } }],
  }, [data]);

  const where = <><AreaPick place={mine} regions={status.regions} everywhere={status.whole_world} fixed onChange={setMine} /><RegionPick place={mine} states={states.length > 1 ? states : []} sketch={sketch} onChange={setMine} /></>;
  if (!data) return <><div className="row-controls">{where}</div><Panel title="Compared with usual"><Waiting resource={resource} /></Panel></>;
  const lastYear = Number(last.slice(0, 4));
  const choose = (year: number, month: number) => setChosen({ year, month });
  // Nothing is called usual until five other years are complete.
  const keys = (usual: boolean) => <Legend items={[{ color: SERIES.harmonized, label: String(data.year), kind: 'line' }, ...usual ? [{ color: INK.normal, label: 'Usual', kind: 'line' as const }, { color: '#33485c', label: 'Middle half of years', kind: 'band' as const }] : []]} />;
  return <>
    <div className="row-controls">
      {where}
      <Pick label="Month" value={String(data.month ?? chosen?.month ?? 1)} options={monthOptions()} onChange={next => choose(data.year ?? chosen?.year ?? lastYear, Number(next))} />
      <Pick label="Year" value={String(data.year ?? chosen?.year ?? lastYear)} options={yearOptions(Array.from({ length: Math.max(1, lastYear - 1999) }, (_, i) => lastYear - i))} onChange={next => choose(Number(next), data.month ?? chosen?.month ?? 1)} />
      {chosen && <button className="button quiet small" onClick={() => setChosen(null)}>Back to the latest month</button>}
    </div>
    {!data.available ? <Panel title={chosen ? `${MONTHS[chosen.month - 1]} ${chosen.year}` : 'Compared with usual'}><Waiting resource={resource} empty="This month is not stored, so it cannot be compared." /></Panel> : <>
      <section className="verdict"><div><h2>{headline(data)}</h2><VerdictText comparison={data} /></div><YearStrip comparison={data} /></section>
      <div className="stats">
        <Stat label={`${MONTHS[data.month - 1]} ${data.year}`} color={SERIES.harmonized} value={number(data.value)} note={data.complete ? 'Whole month, on one scale' : `First ${data.through_day} days, against the same days of other years`} />
        <Stat label="Usual" value={number(data.baseline?.median)} note={data.baseline ? `Median of ${data.baseline.n} other years` : `At least five other years are needed, and there ${data.history.length === 1 ? 'is' : 'are'} ${data.history.length || 'none'}.`} />
        <Stat label="Difference" value={signed(data.difference_percent)} note={data.label} />
        <Stat label="Rank" value={data.years_below == null ? '–' : `${data.history.length - data.years_below + 1} of ${data.history.length + 1}`} note="1 is the most fire" />
      </div>
      <Panel picture title={`Every ${MONTHS[data.month - 1]}`} note={data.complete ? 'Only years with all days known are shown' : `Days 1 to ${data.through_day} of each year`}
        table={{ columns: ['Year', 'On one scale'], rows: [...data.history, { year: data.year, value: data.value }].map(item => [item.year, number(item.value, 1)]) }}>
        <Chart option={historyOption} height={230} label={`${MONTHS[data.month - 1]} in every year`} />
      </Panel>
      <div className="pair">
        <Panel picture title="The shape of the year" note="Each month against its own history"
          table={{ columns: ['Month', String(data.year), 'Usual', 'Middle half'], rows: data.months.map(row => [SHORT_MONTHS[row.month - 1], number(row.current), number(row.median), `${number(row.p25)} to ${number(row.p75)}`]) }}>
          <Chart option={seasonOption} height={250} label="Monthly counts against the usual year" />
          {keys(data.months.some(row => row.median != null))}
        </Panel>
        <Panel picture title="Adding up through the year" note="Total since 1 January"
          table={{ columns: ['Day', String(data.year), 'Usual'], rows: data.running.map(row => [row.day, number(row.current), number(row.median)]) }}>
          <Chart option={runningOption} height={250} label="Running total through the year" />
          {keys(data.running.some(row => row.median != null))}
        </Panel>
      </div>
    </>}
  </>;
}

const WHATS: { value: What | 'usual'; label: string }[] = [{ value: 'months', label: 'Two months' }, { value: 'years', label: 'Two years' }, { value: 'dates', label: 'Two date ranges' }, { value: 'places', label: 'Two places' }, { value: 'usual', label: 'Against usual' }];
export default function ComparePage(props: PageProps) {
  const [what, setWhat] = useKept<What | 'usual'>('what', 'months');
  return <>
    <div className="compare-what"><span>What do you want to compare?</span><Choice label="What to compare" value={what} options={WHATS} onChange={setWhat} /></div>
    {what === 'usual' ? <AgainstUsual {...props} /> : <SideBySide key={what} what={what} status={props.status} selection={props.selection} sketch={props.sketch} />}
  </>;
}
