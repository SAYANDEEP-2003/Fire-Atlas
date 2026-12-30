import { useMemo, useState } from 'react';
import { areaQuery, link, useApi, type Bounds, type Region, type Seasons, type Selection } from '../api';
import { INK, SERIES } from '../colors';
import { SHORT_MONTHS, addDays, dateName, number, parseBounds } from '../format';
import Chart, { axis, tip, tipHead, tooltip } from './Chart';
import { Legend, Panel } from './ui';

const OTHER = '#9fb4c7';
const START = '2001-01-01';

/** The usual year of the chosen place beside another one. Shares of a year, so that a small place can stand beside a large one. */
export default function TwoPlaces({ selection, regions, version }: { selection: Selection; regions: Region[]; version: number }) {
  const [other, setOther] = useState<{ region?: string; bbox?: Bounds; name: string } | null>(null);
  const [typed, setTyped] = useState('');
  const [mistake, setMistake] = useState('');
  const here = useApi<Seasons>(link('/seasons', areaQuery(selection, false)), version);
  const there = useApi<Seasons>(other ? link('/seasons', areaQuery({ region: other.region ?? null, bbox: other.bbox, start: '', end: '' }, false)) : null, version);
  const name = selection.polygon ? 'Drawn area' : selection.bbox ? 'Selected rectangle' : selection.state ? selection.state : regions.find(region => region.code === selection.region)?.name ?? 'All countries';
  const [a, b] = [here.data?.curve, other ? there.data?.curve : undefined];
  const option = useMemo(() => !a ? {} : {
    grid: { left: 8, right: 22, top: 16, bottom: 4, containLabel: true },
    tooltip: { ...tooltip, formatter: (items: { dataIndex: number }[]) => { const i = items[0].dataIndex; return tipHead(dateName(addDays(START, i).slice(5)))
      + tip(SERIES.harmonized, name, `${number(a[i], 2)}%`) + (b ? tip(OTHER, other!.name, `${number(b[i], 2)}%`) : ''); } },
    xAxis: { type: 'category', data: a.map((_, i) => addDays(START, i).slice(5)), boundaryGap: false, ...axis, splitLine: { show: false },
      axisLabel: { ...axis.axisLabel, hideOverlap: true, interval: (_: number, text: string) => text.endsWith('-01'), formatter: (text: string) => SHORT_MONTHS[Number(text.slice(0, 2)) - 1] } },
    yAxis: { type: 'value', ...axis, axisLine: { show: false }, axisLabel: { ...axis.axisLabel, formatter: (value: number) => `${number(value, 1)}%` } },
    series: [{ type: 'line', data: a, symbol: 'none', lineStyle: { color: SERIES.harmonized, width: 2.4 } },
      ...(b ? [{ type: 'line', data: b, symbol: 'none', lineStyle: { color: OTHER, width: 2, type: [7, 4] } }] : [])],
  }, [a, b, name, other]);
  if (!here.data?.available || !a) return null;
  const others = regions.filter(region => region.code !== selection.region || selection.bbox || selection.polygon);
  const peak = (seasons: Seasons | null) => seasons?.seasons[0] ? `is busiest around ${dateName(seasons.seasons[0].peak.usual)}` : 'has no clear season';
  return <Panel title="Beside another place" note="How a usual year’s fire is spread over its days, in percent per day">
    <form className="two-places" onSubmit={event => { event.preventDefault(); const box = parseBounds(typed); if (typeof box === 'string') setMistake(box); else { setMistake(''); setOther({ bbox: box, name: typed.trim() }); } }}>
      {others.length > 0 && <label className="field"><span>Country</span><select value={other?.region ?? ''} onChange={event => { const region = regions.find(item => item.code === event.target.value); setOther(region ? { region: region.code, name: region.name } : null); }}>
        <option value="">Choose one</option>{others.map(region => <option key={region.code} value={region.code}>{region.name}</option>)}</select></label>}
      <label className="field"><span>Or its edges</span><input value={typed} placeholder="92, 22, 95, 26" onChange={event => setTyped(event.target.value)} /></label>
      <button className="button quiet small">Show</button>
      <small className={mistake ? 'is-error' : ''}>{mistake || 'West, south, east, north, inside a country that you imported'}</small>
    </form>
    <Chart option={option} height={230} label="The usual year of both places" />
    <Legend items={[{ color: SERIES.harmonized, label: name, kind: 'line' }, ...(b ? [{ color: OTHER, label: `${other!.name} (dashed)`, kind: 'line' as const }] : [])]} />
    {other && !there.loading && <p className="after-table" style={{ color: INK.normal }}>{there.error ?? (b ? `${name} ${peak(here.data)}. ${other.name} ${peak(there.data)}.` : 'The other place needs at least five complete years.')}</p>}
  </Panel>;
}
