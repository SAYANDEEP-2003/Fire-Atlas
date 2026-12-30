import { useMemo } from 'react';
import type { DayRecord, Season, Seasons } from '../api';
import { INK, SERIES } from '../colors';
import { SHORT_MONTHS, addDays, dateName, day, daysBetween, number } from '../format';
import Chart, { axis, tip, tipHead, tooltip } from './Chart';

/** The days of one year, with the part of the year that was its fire season. */
export default function YearSeason({ record, seasons, year, onMonth }: { record: DayRecord; seasons: Seasons; year: number; onMonth: (month: number) => void }) {
  const found = seasons.seasons.map((season, i) => ({ season, i, row: season.years.find(item => item.year === year) }));
  const days = useMemo(() => {
    const list: { iso: string; value: number | null }[] = [];
    for (let iso = `${year}-01-01`; iso.startsWith(String(year)); iso = addDays(iso, 1)) {
      const at = iso < record.first || iso > record.last ? -1 : daysBetween(record.first, iso) - 1;
      list.push({ iso, value: at < 0 ? null : record.values[at] });
    }
    return list;
  }, [record, year]);
  const option = useMemo(() => {
    const inside = (iso: string) => iso < `${year}-01-01` ? `${year}-01-01` : iso > `${year}-12-31` ? `${year}-12-31` : iso;
    return {
      animation: false,
      grid: { left: 8, right: 14, top: 34, bottom: 4, containLabel: true },
      tooltip: { ...tooltip, formatter: (items: { dataIndex: number }[]) => { const item = days[items[0].dataIndex]; return tipHead(day(item.iso)) + tip(SERIES.harmonized, 'On one scale', item.value == null ? 'not known' : number(item.value)); } },
      xAxis: { type: 'category', data: days.map(item => item.iso), ...axis, splitLine: { show: false }, axisLabel: { ...axis.axisLabel, hideOverlap: true, interval: (_: number, text: string) => text.endsWith('-01'), align: 'left', formatter: (text: string) => SHORT_MONTHS[Number(text.slice(5, 7)) - 1] } },
      yAxis: { type: 'value', ...axis, axisLine: { show: false } },
      series: [{ type: 'bar', data: days.map(item => item.value), barCategoryGap: '12%', itemStyle: { color: SERIES.harmonized } },
        // On its own line, because an area on bars moves to the nearest tick.
        { type: 'line', data: days.map(() => 0), symbol: 'none', silent: true, lineStyle: { opacity: 0 }, markArea: { silent: true, itemStyle: { color: 'rgba(243,239,230,.085)' }, label: { color: INK.strong, fontSize: 12, fontWeight: 600, position: 'top', distance: 8 },
          data: found.flatMap(({ row, i }) => row ? [[{ name: i ? 'Second season' : 'Main season', xAxis: inside(row.start) }, { xAxis: inside(row.end) }]] : []) } }],
    };
  }, [days, seasons, year]);
  const says = (season: Season, first: boolean) => {
    const row = season.years.find(item => item.year === year), name = first ? 'main season' : 'second season';
    const usual = `It usually runs from ${dateName(season.start.usual)} to ${dateName(season.end.usual)}.`;
    return row ? <><b>{first ? 'Main season' : 'Second season'}: {day(row.start)} to {day(row.end)}</b><span>{row.days} days, busiest around {dateName(row.peak.slice(5))}. {usual}</span></>
      : <><b>{first ? 'Main season' : 'Second season'}</b><span>{season.open_now && year === Number(record.last.slice(0, 4)) ? `The ${name} of ${year} is not over yet.` : `Not enough days of ${year} are known to say.`} {usual}</span></>;
  };
  return <>
    <Chart option={option} height={230} label={`Fire on every day of ${year}, with the fire season marked`} count={days.length} stride={1}
      say={i => `${day(days[i].iso)}: ${days[i].value == null ? 'not known' : number(days[i].value)}`} onPick={i => onMonth(Number(days[i].iso.slice(5, 7)) - 1)} />
    <div className="month-buttons" role="group" aria-label="Open a month">{SHORT_MONTHS.map((name, m) => <button key={name} onClick={() => onMonth(m)}>{name}</button>)}</div>
    <ul className="year-seasons">{found.map(({ season, i }) => <li key={i}>{says(season, i === 0)}</li>)}</ul>
  </>;
}
