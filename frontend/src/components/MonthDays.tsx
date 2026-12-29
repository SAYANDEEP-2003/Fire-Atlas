import { useMemo } from 'react';
import { areaQuery, type Bucket, type DayRecord, type Measure, type Selection } from '../api';
import PlaceMap from '../map/PlaceMap';
import type { Bounds } from '../api';
import { INK, SERIES } from '../colors';
import { MONTHS, addDays, compact, day, daysBetween, number, signed } from '../format';
import Chart, { axis, tip, tipHead, tooltip } from './Chart';
import { Stat } from './ui';

/** A report on one month: its counts, every day as a bar, and the same month in every year. */
export default function MonthDays({ record, rows, measure, name, unit, year, month, onDay, onYear, selection, frame, outline, skyKey }: {
  selection: Selection; frame: Bounds | null; outline: [number, number][][] | null; skyKey?: string | null;
  record: DayRecord; rows: Bucket[]; measure: Measure; name: string; unit: string; year: number; month: number; onDay: (iso: string) => void; onYear: (year: number) => void;
}) {
  const days = useMemo(() => Array.from({ length: new Date(Date.UTC(year, month + 1, 0)).getUTCDate() }, (_, i) => {
    const iso = addDays(`${year}-${String(month + 1).padStart(2, '0')}-01`, i);
    return { iso, value: iso < record.first || iso > record.last ? null : record.values[daysBetween(record.first, iso) - 1] };
  }), [record, year, month]);
  const dates = `${areaQuery(selection, false)}&start=${days[0].iso}&end=${days[days.length - 1].iso}`;
  const same = useMemo(() => rows.filter(row => Number(row.period_start.slice(5, 7)) === month + 1).map(row => ({ year: Number(row.period_start.slice(0, 4)), row })), [rows, month]);
  const now = same.find(item => item.year === year)?.row;
  const others = same.filter(item => item.year !== year && item.row.complete && item.row[measure] != null).map(item => item.row[measure]!).sort((a, b) => a - b);
  const usual = others.length >= 5 ? (others[(others.length - 1) >> 1] + others[others.length >> 1]) / 2 : null;
  const change = usual && now?.complete && now[measure] != null ? (now[measure]! / usual - 1) * 100 : null;
  const known = days.filter(item => item.value != null);
  const best = known.reduce<(typeof days)[number] | null>((top, item) => item.value! > (top?.value ?? 0) ? item : top, null);
  const option = useMemo(() => ({
    animation: false, grid: { left: 8, right: 14, top: 26, bottom: 4, containLabel: true },
    tooltip: { ...tooltip, formatter: (items: { dataIndex: number }[]) => { const item = days[items[0].dataIndex]; return tipHead(day(item.iso)) + tip(SERIES[measure], name, item.value == null ? 'not known' : number(item.value, item.value < 10 ? 1 : 0)); } },
    xAxis: { type: 'category', data: days.map((_, i) => String(i + 1)), ...axis, splitLine: { show: false }, axisLabel: { ...axis.axisLabel, hideOverlap: true } },
    yAxis: { type: 'value', ...axis, axisLine: { show: false }, axisLabel: { ...axis.axisLabel, formatter: (value: number) => compact(value) } },
    series: [{ type: 'bar', barMaxWidth: 26, data: days.map(item => ({ value: item.value, itemStyle: item === best ? { color: SERIES[measure] } : { color: SERIES[measure], opacity: .72 } })), itemStyle: { borderRadius: [3, 3, 0, 0] },
      label: { show: true, position: 'top', color: INK.strong, fontSize: 11, formatter: (item: { dataIndex: number; value: number }) => days[item.dataIndex] === best ? compact(item.value) : '' } }],
  }), [days, measure]);
  const yearsOption = useMemo(() => ({
    animation: false, grid: { left: 8, right: 14, top: 26, bottom: 4, containLabel: true },
    tooltip: { ...tooltip, formatter: (items: { dataIndex: number }[]) => { const item = same[items[0].dataIndex]; return tipHead(`${MONTHS[month]} ${item.year}`) + tip(SERIES[measure], name, number(item.row[measure])) + (item.row.complete ? '' : 'Not every day is known.'); } },
    xAxis: { type: 'category', data: same.map(item => String(item.year)), ...axis, splitLine: { show: false }, axisLabel: { ...axis.axisLabel, hideOverlap: true } },
    yAxis: { type: 'value', ...axis, axisLine: { show: false }, axisLabel: { ...axis.axisLabel, formatter: (value: number) => compact(value) } },
    series: [{ type: 'bar', barMaxWidth: 30, itemStyle: { borderRadius: [3, 3, 0, 0] }, data: same.map(item => ({ value: item.row[measure], itemStyle: { color: item.year === year ? SERIES[measure] : INK.chart } })),
      label: { show: true, position: 'top', color: INK.strong, fontSize: 11, formatter: (item: { dataIndex: number; value: number }) => same[item.dataIndex].year === year ? compact(item.value) : '' } }],
  }), [same, measure, year, month]);
  return <>
    <div className="stats month-stats">
      <Stat label="On one scale" color={SERIES.harmonized} value={number(now?.harmonized)} note="both cameras, counted alike" />
      <Stat label="MODIS" color={SERIES.modis} value={number(now?.modis)} note="hot spots" />
      <Stat label="VIIRS" color={SERIES.viirs} value={number(now?.viirs)} note={now && !now.viirs_days ? 'no days known in this month' : 'hot spots'} />
      <Stat label="Against usual" value={change === null ? '–' : signed(change)} note={change === null ? 'needs a whole month and five other years' : `usual is ${number(usual)} ${unit}`} />
    </div>
    <p className="step-says">{!known.length ? `No day of ${MONTHS[month]} ${year} is known here.` : <>{number(known.reduce((sum, item) => sum + item.value!, 0))} {unit} in {known.length} known days.{best && <> The busiest was <b>{day(best.iso)}</b>, with {number(best.value, best.value! < 10 ? 1 : 0)}.</>}</>}</p>
    <Chart option={option} height={230} label={`Every day of ${MONTHS[month]} ${year}`} count={days.length} say={i => `${day(days[i].iso)}: ${days[i].value == null ? 'not known' : number(days[i].value)}`} onPick={i => onDay(days[i].iso)} />
    {known.length > 0 && <><h3 className="report-head">Where it burned <span>Zoom in for rivers, towns, streets and buildings.</span></h3>
      <PlaceMap key={selection.state ?? ''} query={dates} frame={frame} outline={outline} country={selection.region} skyKey={skyKey} tall={420} label={`Map of the fire in ${MONTHS[month]} ${year}`} /></>}
    <h3 className="report-head">{MONTHS[month]} in every year <span>Click a year to open the same month there.</span></h3>
    <Chart option={yearsOption} height={190} label={`${MONTHS[month]} in every year`} count={same.length} say={i => `${same[i].year}: ${number(same[i].row[measure])}`} onPick={i => onYear(same[i].year)} />
  </>;
}
