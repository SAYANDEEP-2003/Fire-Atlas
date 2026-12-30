import { useMemo, useState } from 'react';
import { areaQuery, link, useApi, type Bucket, type Region, type Selection, type Series, type Shapes, type Status } from '../api';
import { SERIES } from '../colors';
import { MONTHS, SHORT_MONTHS, addDays, compact, day, daysBetween, number } from '../format';
import Chart, { axis, tip, tipHead, tooltip } from './Chart';
import type { Extent } from './Controls';
import { Choice, Legend, Panel, Waiting } from './ui';

export type What = 'months' | 'years' | 'dates' | 'places';
interface Place { region: string; state?: string }
interface Side { place: Place; start: string; end: string; name: string }
type Row = [modis: number | null, viirs: number | null, one: number | null];
const RECORDS = [{ name: 'Harmonized', about: 'both sensors on one scale', color: SERIES.harmonized, at: 2 }, { name: 'MODIS', about: 'raw detections', color: SERIES.modis, at: 0 }, { name: 'VIIRS', about: 'raw detections', color: SERIES.viirs, at: 1 }] as const;
const OTHER = '#9fb4c7';
const length = (side: Side) => daysBetween(side.start, side.end);
const monthEnd = (year: number, month: number) => addDays(month === 12 ? `${year + 1}-01-01` : `${year}-${String(month + 1).padStart(2, '0')}-01`, -1);
const later = (a: string, b: string) => a > b ? a : b, earlier = (a: string, b: string) => a < b ? a : b;

const total = (rows: Row[], at: 0 | 1 | 2) => rows.some(row => row[at] != null) ? rows.reduce((sum, row) => sum + (row[at] ?? 0), 0) : null;
/** Joins days into weeks or 30 days, so that long spans stay readable. A last part that is not whole is left out of the chart. */
const steps = (rows: Row[], at: 0 | 1 | 2, step: number) => Array.from({ length: Math.max(1, Math.floor(rows.length / step)) }, (_, i) => total(rows.slice(i * step, (i + 1) * step), at));
/** One row for each day of the side. A day that no satellite covered is empty. */
function daysOf(side: Side, series: Bucket[]): Row[] {
  const rows: Row[] = Array.from({ length: length(side) }, () => [null, null, null]);
  for (const item of series) { const at = daysBetween(side.start, item.period_start) - 1; if (rows[at]) rows[at] = [item.modis, item.viirs, item.harmonized]; }
  return rows;
}

function MonthPicker({ letter, value, extent, onChange }: { letter: string; value: [number, number]; extent: Extent; onChange: (value: [number, number]) => void }) {
  const known = (year: number, month: number) => { const text = `${year}-${String(month).padStart(2, '0')}`; return text >= extent.first.slice(0, 7) && text <= extent.last.slice(0, 7); };
  const pick = (year: number, month: number) => { while (!known(year, month)) month += `${year}-${String(month).padStart(2, '0')}` > extent.last ? -1 : 1; onChange([year, month]); };
  return <div className="side-pick"><b className={`side-letter is-${letter}`}>{letter}</b>
    <label className="field"><span>Month</span><select value={value[1]} onChange={event => pick(value[0], Number(event.target.value))}>{MONTHS.map((name, i) => <option key={name} value={i + 1} disabled={!known(value[0], i + 1)}>{name}</option>)}</select></label>
    <label className="field"><span>Year</span><select value={value[0]} onChange={event => pick(Number(event.target.value), value[1])}>{yearsOf(extent).map(year => <option key={year}>{year}</option>)}</select></label></div>;
}
const yearsOf = (extent: Extent) => { const [first, last] = [Number(extent.first.slice(0, 4)), Number(extent.last.slice(0, 4))]; return Array.from({ length: last - first + 1 }, (_, i) => last - i); };
/** A country, and one of its states if the reader wants. */
function PlacePicker({ value, regions, onChange, label = 'Place' }: { value: Place; regions: Region[]; onChange: (value: Place) => void; label?: string }) {
  const states = useApi<Shapes>(link('/shapes', `region=${value.region}`)).data?.states ?? [];
  return <><label className="field"><span>{label}</span><select value={value.region} onChange={event => onChange({ region: event.target.value })}>{regions.map(region => <option key={region.code} value={region.code}>{region.name}</option>)}</select></label>
    {states.length > 1 && <label className="field"><span>Region inside it</span><select value={value.state ?? ''} onChange={event => onChange({ region: value.region, state: event.target.value || undefined })}><option value="">All of it</option>{states.map(state => <option key={state.name}>{state.name}</option>)}</select></label>}</>;
}
function DatePicker({ value, extent, onChange }: { value: [string, string]; extent: Extent; onChange: (value: [string, string]) => void }) {
  const set = (i: 0 | 1, text: string) => { if (!text || text < extent.first || text > extent.last) return; const next: [string, string] = [...value]; next[i] = text; if (next[0] > next[1]) next[1 - i] = text; onChange(next); };
  return <><label className="field"><span>From</span><input type="date" min={extent.first} max={extent.last} value={value[0]} onChange={event => set(0, event.target.value)} /></label>
    <label className="field"><span>To</span><input type="date" min={extent.first} max={extent.last} value={value[1]} onChange={event => set(1, event.target.value)} /></label></>;
}

/** Two months, years, spans of dates or places beside each other, for each sensor alone and for both on one scale. */
export default function SideBySide({ what, status, selection }: { what: What; status: Status; selection: Selection }) {
  const regions = status.regions;
  const extent = useMemo<Extent>(() => { const all = regions.flatMap(region => Object.values(region.sensors)); return { first: all.map(item => item!.first).sort()[0], last: all.map(item => item!.last).sort().reverse()[0] }; }, [regions]);
  const { first: FIRST, last: LAST } = extent, [lastYear, lastMonth] = [Number(LAST.slice(0, 4)), Number(LAST.slice(5, 7))];
  const mine: Place = { region: selection.region ?? regions[0].code, state: selection.region && !selection.bbox && !selection.polygon ? selection.state : undefined };
  const [place, setPlace] = useState<Place>(mine);
  const [months, setMonths] = useState<[number, number][]>([[lastYear, lastMonth], [Math.max(Number(FIRST.slice(0, 4)), lastYear - 1), lastMonth]]);
  const [years, setYears] = useState([lastYear, Math.max(Number(FIRST.slice(0, 4)), lastYear - 1)]);
  const [ranges, setRanges] = useState<[string, string][]>(what === 'places' ? [[later(FIRST, addDays(LAST, -364)), LAST], [later(FIRST, addDays(LAST, -364)), LAST]] : [[later(FIRST, addDays(LAST, -44)), LAST], [later(FIRST, addDays(LAST, -409)), later(FIRST, addDays(LAST, -365))]]);
  const [places, setPlaces] = useState<Place[]>(mine.region === 'IND' ? [{ region: 'IND', state: mine.state ?? 'Punjab' }, { region: 'IND', state: mine.state === 'Haryana' ? 'Punjab' : 'Haryana' }] : [mine, { region: (regions.find(region => region.code !== mine.region) ?? regions[0]).code }]);
  const [record, setRecord] = useState<'Harmonized' | 'MODIS' | 'VIIRS'>('Harmonized');
  const change = <T,>(list: T[], i: number, value: T) => list.map((item, k) => k === i ? value : item);

  const nameOf = (item: Place) => item.state ?? regions.find(region => region.code === item.region)?.name ?? item.region;
  const cut = what === 'years' && years.includes(lastYear) && LAST.slice(5) < '12-31';
  const sides = useMemo<Side[]>(() => [0, 1].map(i => {
    if (what === 'months') { const [year, month] = months[i]; return { place, start: later(FIRST, `${year}-${String(month).padStart(2, '0')}-01`), end: earlier(LAST, monthEnd(year, month)), name: `${MONTHS[month - 1]} ${year}` }; }
    if (what === 'years') return { place, start: later(FIRST, `${years[i]}-01-01`), end: earlier(LAST, `${years[i]}-${cut ? LAST.slice(5) : '12-31'}`), name: String(years[i]) };
    if (what === 'places') return { place: places[i], start: ranges[0][0], end: ranges[0][1], name: nameOf(places[i]) };
    return { place, start: ranges[i][0], end: ranges[i][1], name: `${day(ranges[i][0])} to ${day(ranges[i][1])}` };
  }), [what, place, months, years, ranges, places, cut, extent]);
  const address = (side: Side) => link('/series', `${areaQuery({ ...side.place, start: side.start, end: side.end })}&period=day`);
  const left = useApi<Series>(address(sides[0])), right = useApi<Series>(address(sides[1]));
  const rows = useMemo(() => [daysOf(sides[0], left.data?.series ?? []), daysOf(sides[1], right.data?.series ?? [])], [left.data, right.data]);
  const loaded = left.data && right.data && !left.loading && !right.loading;
  const perDay = Math.abs(length(sides[0]) / length(sides[1]) - 1) > .12;
  const amounts = RECORDS.map(item => ({ ...item, values: rows.map((list, i) => { const sum = total(list, item.at); return sum == null ? null : perDay ? sum / length(sides[i]) : sum; }) }));
  const change100 = (values: (number | null)[]) => values[0] == null || !values[1] ? null : (values[0] / values[1] - 1) * 100;
  const [one, modis, viirs] = amounts.map(item => change100(item.values));
  const says = (value: number | null) => value == null ? 'cannot say' : Math.abs(value) < 1 ? 'no real change' : `${number(Math.abs(value))}% ${value > 0 ? 'more' : 'less'}`;
  const title = one == null ? 'These two cannot be compared' : Math.abs(one) < 1 ? `${sides[0].name} and ${sides[1].name} had about the same fire` : `${sides[0].name} had ${says(one)} fire ${perDay ? 'per day ' : ''}than ${sides[1].name}`;

  const step = Math.max(...sides.map(length)) > 500 ? 30 : Math.max(...sides.map(length)) > 100 ? 7 : 1;
  const unit = step === 1 ? 'per day' : step === 7 ? 'per week' : 'per 30 days';
  const lines = useMemo(() => sides.map((_, i) => RECORDS.map(item => steps(rows[i], item.at, step))), [rows, step]);
  const top = Math.max(1, ...lines.flat(2).map(value => value ?? 0));
  const grid = { left: 8, right: 18, top: 14, bottom: 4, containLabel: true };
  const label = (i: number, k: number) => { const text = addDays(sides[i].start, k * step); return `${Number(text.slice(8))} ${SHORT_MONTHS[Number(text.slice(5, 7)) - 1]}${step === 30 ? ` ${text.slice(0, 4)}` : ''}`; };
  const yAxis = { type: 'value', ...axis, axisLine: { show: false }, axisLabel: { ...axis.axisLabel, formatter: (value: number) => compact(value) } };
  const nice = (value: number) => { const size = 10 ** Math.floor(Math.log10(value)); return [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find(part => part * size >= value)! * size; };
  const sideOption = (i: number) => ({
    grid, yAxis: { ...yAxis, max: nice(top) },
    tooltip: { ...tooltip, formatter: (items: { dataIndex: number }[]) => { const k = items[0].dataIndex; return tipHead(label(i, k)) + RECORDS.map((item, r) => tip(item.color, item.name, lines[i][r][k] == null ? 'no satellite' : number(lines[i][r][k]!))).join(''); } },
    xAxis: { type: 'category', data: lines[i][0].map((_, k) => label(i, k)), boundaryGap: false, ...axis, splitLine: { show: false } },
    series: [2, 1, 0].map(r => ({ type: 'line', data: lines[i][r], symbol: 'none', lineStyle: { color: RECORDS[r].color, width: r === 0 ? 2.6 : 1.8 }, z: r === 0 ? 4 : 3 })),
  });
  const chosen = RECORDS.findIndex(item => item.name === record);
  const overOption = {
    grid, yAxis,
    tooltip: { ...tooltip, formatter: (items: { dataIndex: number }[]) => { const k = items[0].dataIndex; return tipHead(step === 1 ? `Day ${k + 1}` : `From day ${k * step + 1}`) + [0, 1].map(i => tip(i ? OTHER : RECORDS[chosen].color, `${sides[i].name}${k < lines[i][chosen].length ? `, ${label(i, k)}` : ''}`, lines[i][chosen][k] == null ? '–' : number(lines[i][chosen][k]!))).join(''); } },
    xAxis: { type: 'category', data: Array.from({ length: Math.max(lines[0][0].length, lines[1][0].length) }, (_, k) => what === 'dates' ? `Day ${k * step + 1}` : label(0, k)), boundaryGap: false, ...axis, splitLine: { show: false } },
    series: [{ type: 'line', data: lines[1][chosen], symbol: 'none', lineStyle: { color: OTHER, width: 2, type: [7, 4] } }, { type: 'line', data: lines[0][chosen], symbol: 'none', lineStyle: { color: RECORDS[chosen].color, width: 2.6 } }],
  };
  return <>
    <div className="side-picks">
      {what !== 'places' && <PlacePicker value={place} regions={regions} onChange={setPlace} label="Place, for both" />}
      {what === 'months' && [0, 1].map(i => <MonthPicker key={i} letter={'AB'[i]} extent={extent} value={months[i]} onChange={value => setMonths(change(months, i, value))} />)}
      {what === 'years' && [0, 1].map(i => <div key={i} className="side-pick"><b className={`side-letter is-${'AB'[i]}`}>{'AB'[i]}</b><label className="field"><span>Year</span><select value={years[i]} onChange={event => setYears(change(years, i, Number(event.target.value)))}>{yearsOf(extent).map(year => <option key={year}>{year}</option>)}</select></label></div>)}
      {what === 'dates' && [0, 1].map(i => <div key={i} className="side-pick"><b className={`side-letter is-${'AB'[i]}`}>{'AB'[i]}</b><DatePicker extent={extent} value={ranges[i]} onChange={value => setRanges(change(ranges, i, value))} /></div>)}
      {what === 'places' && <>{[0, 1].map(i => <div key={i} className="side-pick"><b className={`side-letter is-${'AB'[i]}`}>{'AB'[i]}</b><PlacePicker value={places[i]} regions={regions} onChange={value => setPlaces(change(places, i, value))} /></div>)}<DatePicker extent={extent} value={ranges[0]} onChange={value => setRanges([value, value])} /></>}
    </div>
    {!loaded && <Waiting resource={left.error ? left : right} />}
    {loaded && <>
    <section className="versus">
      <div className="versus-words"><h2>{title}</h2>
        <p>That is the harmonized record. MODIS alone says {says(modis)}, and VIIRS alone says {says(viirs)}. VIIRS sees smaller fires, so it always counts more, and raw counts move when a satellite starts or stops. The harmonized record corrects for both.</p>
        {perDay && <p className="versus-note">The two spans are not equally long ({length(sides[0])} and {length(sides[1])} days), so these are averages per day.</p>}
        {cut && <p className="versus-note">{lastYear} is stored up to {day(LAST)}, so both years count from 1 January to that date.</p>}
      </div>
      <div className="versus-bars">{amounts.map((item, r) => { const most = Math.max(...item.values.map(value => value ?? 0), 1), difference = [one, modis, viirs][r]; return <div key={item.name} className="versus-row">
        <div className="versus-head"><b><i style={{ background: item.color }} />{item.name}</b><small>{item.about}</small><strong>{difference == null ? '–' : `${difference > 0 ? '+' : '−'}${number(Math.abs(difference))}%`}</strong></div>
        {item.values.map((value, i) => <div key={i} className="versus-line"><span className={`side-letter is-${'AB'[i]}`}>{'AB'[i]}</span><span className="versus-track"><i style={{ width: `${(value ?? 0) / most * 100}%`, background: item.color, opacity: i ? .5 : 1 }} /></span><span className="versus-value">{value == null ? 'not flying' : number(value)}</span></div>)}
      </div>; })}</div>
    </section>
    <div className="pair">{sides.map((side, i) => <Panel key={i} picture="" title={`${'AB'[i]}. ${side.name}`} note={`${nameOf(side.place)}, ${unit}. Both sides use the same height`}
      table={{ columns: ['From', 'Harmonized', 'MODIS', 'VIIRS'], rows: lines[i][0].map((_, k) => [label(i, k), ...lines[i].map(line => number(line[k]))]) }}>
      <Chart option={sideOption(i)} height={240} label={`MODIS, VIIRS and harmonized fire, ${side.name}`} />
      <Legend items={RECORDS.map(item => ({ color: item.color, label: item.name, kind: 'line' as const }))} /></Panel>)}</div>
    <Panel picture={`${record}. ${[...new Set(sides.map(side => nameOf(side.place)))].join(' and ')}`} title="Laid over each other" note={`One record at a time, ${unit}`} action={<Choice label="Record" value={record} options={RECORDS.map(item => ({ value: item.name, label: item.name }))} onChange={setRecord} />}>
      <Chart option={overOption} height={260} label={`${record}: ${sides[0].name} and ${sides[1].name}`} />
      <Legend items={[{ color: RECORDS[chosen].color, label: `A. ${sides[0].name}`, kind: 'line' }, { color: OTHER, label: `B. ${sides[1].name} (dashed)`, kind: 'line' }]} />
    </Panel>
    </>}
  </>;
}
