import { useMemo, useState } from 'react';
import { useKept } from '../kept';
import { areaQuery, link, useApi, type Bucket, type Selection, type Series, type Shapes, type Status } from '../api';
import { SERIES } from '../colors';
import { MONTHS, SHORT_MONTHS, addDays, compact, day, daysBetween, number } from '../format';
import Chart, { axis, tip, tipHead, tooltip } from './Chart';
import { areaOf, inArea, inRegion, isDrawn, placeOf, samePlace, type Place, type Sketch } from '../place';
import { AreaPick, RegionPick, areaName, type Extent } from './Controls';
import Pick, { DateField, monthOptions, yearOptions } from './Pick';
import { Choice, Legend, Panel, Waiting } from './ui';
import { isLate, lateText } from '../late';

export type What = 'months' | 'years' | 'dates' | 'places';
interface Side { place: Place; start: string; end: string; name: string }
type Row = [modis: number | null, viirs: number | null, one: number | null];
const RECORDS = [{ name: 'One scale', about: 'both sensors on one scale', color: SERIES.harmonized, at: 2 }, { name: 'MODIS', about: 'raw detections', color: SERIES.modis, at: 0 }, { name: 'VIIRS', about: 'raw detections', color: SERIES.viirs, at: 1 }] as const;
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

const yearsOf = (extent: Extent) => { const [first, last] = [Number(extent.first.slice(0, 4)), Number(extent.last.slice(0, 4))]; return Array.from({ length: last - first + 1 }, (_, i) => last - i); };
function MonthPicker({ value, extent, onChange }: { value: [number, number]; extent: Extent; onChange: (value: [number, number]) => void }) {
  const known = (year: number, month: number) => { const text = `${year}-${String(month).padStart(2, '0')}`; return text >= extent.first.slice(0, 7) && text <= extent.last.slice(0, 7); };
  const pick = (year: number, month: number) => { while (!known(year, month)) month += `${year}-${String(month).padStart(2, '0')}` > extent.last ? -1 : 1; onChange([year, month]); };
  return <><Pick label="Month" value={String(value[1])} options={monthOptions(month => !known(value[0], month))} onChange={next => pick(value[0], Number(next))} />
    <Pick label="Year" value={String(value[0])} options={yearOptions(yearsOf(extent))} onChange={next => pick(Number(next), value[1])} /></>;
}
function DatePicker({ value, extent, onChange }: { value: [string, string]; extent: Extent; onChange: (value: [string, string]) => void }) {
  const set = (i: 0 | 1, text: string) => { const next: [string, string] = [...value]; next[i] = text; if (next[0] > next[1]) next[1 - i] = text; onChange(next); };
  return <><DateField label="From" first={extent.first} last={extent.last} value={value[0]} onChange={iso => set(0, iso)} /><DateField label="To" first={extent.first} last={extent.last} value={value[1]} onChange={iso => set(1, iso)} /></>;
}
/** The area and the region of one side. The area of side A comes from the other pages, so it is only shown. */
function PlacePicker({ value, status, sketch, fixed = false, onChange }: { value: Place; status: Status; sketch: Sketch | null; fixed?: boolean; onChange: (value: Place) => void }) {
  const area = areaOf(value), states = useApi<Shapes>(area ? link('/shapes', `region=${area}`) : null).data?.states ?? [];
  return <><AreaPick place={value} regions={status.regions} everywhere={status.whole_world} fixed={fixed} onChange={onChange} />
    <RegionPick place={value} states={states.length > 1 ? states.map(state => state.name) : []} sketch={sketch} onChange={onChange} /></>;
}
const yearBefore = (iso: string) => { const text = `${Number(iso.slice(0, 4)) - 1}${iso.slice(4)}`; return text.endsWith('02-29') ? `${text.slice(0, 8)}28` : text; };

/** Two months, years, spans of dates or places beside each other, for each sensor alone and for both on one scale. Side A begins with what the other pages show. */
export default function SideBySide({ what, status, selection, sketch }: { what: What; status: Status; selection: Selection; sketch: Sketch | null }) {
  const regions = status.regions;
  const extent = useMemo<Extent>(() => { const all = regions.flatMap(region => Object.values(region.sensors)); return { first: all.map(item => item!.first).sort()[0], last: all.map(item => item!.last).sort().reverse()[0] }; }, [regions]);
  const { first: FIRST, last: LAST } = extent, lastYear = Number(LAST.slice(0, 4)), mine = placeOf(selection), [endYear, endMonth] = [Number(selection.end.slice(0, 4)), Number(selection.end.slice(5, 7))];
  const yearOk = (year: number) => Math.max(Number(FIRST.slice(0, 4)), year);
  // What was chosen here stays while the reader looks at other pages, until the place or the dates of the study change.
  const key = `${what} ${JSON.stringify(selection)}`;
  const [months, setMonths] = useKept<[number, number][]>(`months ${key}`, [[endYear, endMonth], `${endYear - 1}-${String(endMonth).padStart(2, '0')}` < FIRST.slice(0, 7) ? [Number(FIRST.slice(0, 4)), Number(FIRST.slice(5, 7))] : [endYear - 1, endMonth]]);
  const [years, setYears] = useKept(`years ${key}`, [endYear, yearOk(endYear - 1)]);
  const [ranges, setRanges] = useKept<[string, string][]>(`dates ${key}`, [[selection.start, selection.end], [later(FIRST, yearBefore(selection.start)), later(FIRST, yearBefore(selection.end))]]);
  // Side B begins with the same place, and in "Two places" with another one: the neighbour in the list, or the next country.
  const [places, setPlaces] = useKept<Place[]>(`places ${key}`, () => {
    if (what !== 'places') return [mine, mine];
    const area = areaOf(mine);
    if (area === 'IND') return [mine, inRegion(mine, mine.state === 'Punjab' ? 'Haryana' : 'Punjab')];
    return [mine, isDrawn(mine) || mine.state ? inRegion(mine, '') : inArea(mine, (regions.find(region => region.code !== area) ?? regions[0]).code)];
  });
  // The region that is chosen for A also moves B along, until B has a place of its own.
  const [apart, setApart] = useKept(`apart ${key}`, what === 'places');
  const setA = (next: Place) => setPlaces([next, apart ? places[1] : next]), setB = (next: Place) => { setApart(true); setPlaces([places[0], next]); };
  const [record, setRecord] = useState<'One scale' | 'MODIS' | 'VIIRS'>('One scale');
  const change = <T,>(list: T[], i: number, value: T) => list.map((item, k) => k === i ? value : item);

  const nameOf = (item: Place) => isDrawn(item) ? 'Drawn area' : item.state ?? areaName(item, regions, status.whole_world);
  const cut = what === 'years' && years.includes(lastYear) && LAST.slice(5) < '12-31';
  const sides = useMemo<Side[]>(() => {
    const spans = [0, 1].map(i => {
      if (what === 'months') { const [year, month] = months[i]; return { start: later(FIRST, `${year}-${String(month).padStart(2, '0')}-01`), end: earlier(LAST, monthEnd(year, month)), when: `${MONTHS[month - 1]} ${year}` }; }
      if (what === 'years') return { start: later(FIRST, `${years[i]}-01-01`), end: earlier(LAST, `${years[i]}-${cut ? LAST.slice(5) : '12-31'}`), when: String(years[i]) };
      const [start, end] = ranges[what === 'places' ? 0 : i]; return { start, end, when: start === end ? day(start) : `${day(start)} to ${day(end)}` };
    });
    // A side is named by what differs: its place, its time, or both.
    const sameTime = spans[0].when === spans[1].when, sameSpot = samePlace(places[0], places[1]);
    return spans.map(({ start, end, when }, i) => ({ place: places[i], start, end, name: sameTime && !sameSpot ? nameOf(places[i]) : sameSpot ? when : `${nameOf(places[i])}, ${when}` }));
  }, [what, months, years, ranges, places, cut, extent]);
  const address = (side: Side) => link('/series', `${areaQuery({ ...side.place, start: side.start, end: side.end })}&period=day`);
  const left = useApi<Series>(address(sides[0])), right = useApi<Series>(address(sides[1]));
  const rows = useMemo(() => [daysOf(sides[0], left.data?.series ?? []), daysOf(sides[1], right.data?.series ?? [])], [left.data, right.data]);
  const loaded = left.data && right.data && !left.loading && !right.loading;
  const perDay = Math.abs(length(sides[0]) / length(sides[1]) - 1) > .12;
  const amounts = RECORDS.map(item => ({ ...item, values: rows.map((list, i) => { const sum = total(list, item.at); return sum == null ? null : perDay ? sum / length(sides[i]) : sum; }) }));
  const change100 = (values: (number | null)[]) => values[0] == null || !values[1] ? null : (values[0] / values[1] - 1) * 100;
  const [one, modis, viirs] = amounts.map(item => change100(item.values));
  const alone = (name: string, value: number | null) => value == null ? `${name} alone cannot say, because it did not see both sides` : `${name} alone says ${says(value)}`;
  const says = (value: number | null) => value == null ? 'nothing' : Math.abs(value) < 1 ? 'no real change' : `${number(Math.abs(value))}% ${value > 0 ? 'more' : 'less'}`;
  const title = one == null ? 'These two cannot be compared' : Math.abs(one) < 1 ? `${sides[0].name} and ${sides[1].name} had about the same fire` : `${sides[0].name} had ${says(one)} fire ${perDay ? 'per day ' : ''}than ${sides[1].name}`;

  // A difference counts as clear when it is more than twice what the scale is usually off by. The server says the same of a month against usual.
  const off = Math.max(left.data?.scale_error_percent ?? 0, right.data?.scale_error_percent ?? 0), [a, b] = amounts[0].values;
  const sure = off && a != null && b != null && Math.max(a, b) > 0 ? Math.abs(a - b) > 2 * off / 100 * Math.max(a, b) : null;
  const late = sides.findIndex((side, i) => isLate(side.start, total(rows[i], 0), total(rows[i], 2)));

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
      {[0, 1].map(i => <div key={i} className="side-pick" role="group" aria-label={`Side ${'AB'[i]}`}><b className={`side-letter is-${'AB'[i]}`}>{'AB'[i]}</b>
        <PlacePicker value={places[i]} status={status} sketch={sketch} fixed={i === 0} onChange={i ? setB : setA} />
        {what === 'months' && <MonthPicker extent={extent} value={months[i]} onChange={value => setMonths(change(months, i, value))} />}
        {what === 'years' && <Pick label="Year" value={String(years[i])} options={yearOptions(yearsOf(extent))} onChange={next => setYears(change(years, i, Number(next)))} />}
        {what === 'dates' && <DatePicker extent={extent} value={ranges[i]} onChange={value => setRanges(change(ranges, i, value))} />}
      </div>)}
      {what === 'places' && <div className="side-pick"><b className="side-both">Both</b><DatePicker extent={extent} value={ranges[0]} onChange={value => setRanges([value, value])} /></div>}
    </div>
    <p className="side-note">The area of A is the one you chose on Home, Overview or Map. Its region and time can be changed here, and everything of B.</p>
    {!loaded && <Waiting resource={left.error ? left : right} />}
    {loaded && <>
    <section className="versus">
      <div className="versus-words"><h2>{title}</h2>
        <p>That is counted on one scale. {alone('MODIS', modis)}. {alone('VIIRS', viirs)}. VIIRS sees smaller fires, so it usually counts more, and raw counts move when a satellite starts or stops. One scale corrects for both.</p>
        {sure != null && <p>{sure ? `The scale itself is off by about ${number(off, 1)}% in a typical month for a place of this size, so this difference is clear.` : `The scale itself is off by about ${number(off, 1)}% in a typical month for a place of this size, so a difference this small may come from the scale and not from the fire.`}</p>}
        {late >= 0 && <p className="versus-note">{sides[late].name}: {lateText(total(rows[late], 0)!, total(rows[late], 2)!)}</p>}
        {perDay && <p className="versus-note">The two spans are not equally long ({length(sides[0])} and {length(sides[1])} days), so these are averages per day.</p>}
        {cut && <p className="versus-note">{lastYear} is stored up to {day(LAST)}, so both years count from 1 January to that date.</p>}
      </div>
      <div className="versus-bars">{amounts.map((item, r) => { const most = Math.max(...item.values.map(value => value ?? 0), 1), difference = [one, modis, viirs][r]; return <div key={item.name} className="versus-row">
        <div className="versus-head"><b><i style={{ background: item.color }} />{item.name}</b><small>{item.about}</small><strong>{difference == null ? '–' : `${difference > 0 ? '+' : '−'}${number(Math.abs(difference))}%`}</strong></div>
        {item.values.map((value, i) => <div key={i} className="versus-line"><span className={`side-letter is-${'AB'[i]}`}>{'AB'[i]}</span><span className="versus-track"><i style={{ width: `${(value ?? 0) / most * 100}%`, background: item.color, opacity: i ? .5 : 1 }} /></span><span className="versus-value">{value == null ? 'not flying' : number(value)}</span></div>)}
      </div>; })}</div>
    </section>
    <div className="pair">{sides.map((side, i) => <Panel key={i} picture="" title={`${'AB'[i]}. ${side.name}`} note={`${side.name.startsWith(nameOf(side.place)) ? '' : `${nameOf(side.place)}, `}${unit}. Both sides use the same height`}
      table={{ columns: ['From', 'One scale', 'MODIS', 'VIIRS'], rows: lines[i][0].map((_, k) => [label(i, k), ...lines[i].map(line => number(line[k]))]) }}>
      <Chart option={sideOption(i)} height={240} label={`MODIS, VIIRS and harmonized fire, ${side.name}`} />
      <Legend items={RECORDS.map(item => ({ color: item.color, label: item.name, kind: 'line' as const }))} /></Panel>)}</div>
    <Panel picture={`${record}. ${[...new Set(sides.map(side => nameOf(side.place)))].join(' and ')}`} title="Laid over each other" note={`One record at a time, ${unit}`} action={<Choice label="Record" value={record} options={RECORDS.map(item => ({ value: item.name, label: item.name }))} onChange={setRecord} />}>
      <Chart option={overOption} height={260} label={`${record}: ${sides[0].name} and ${sides[1].name}`} />
      <Legend items={[{ color: RECORDS[chosen].color, label: `A. ${sides[0].name}`, kind: 'line' }, { color: OTHER, label: `B. ${sides[1].name} (dashed)`, kind: 'line' }]} />
    </Panel>
    </>}
  </>;
}
