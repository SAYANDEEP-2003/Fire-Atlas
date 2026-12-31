import { useMemo, useState } from 'react';
import { areaQuery, useApi, type Bucket, type Comparison, type Model, type Seasons, type Series } from '../api';
import { arrivals } from '../arrivals';
import { INK, SERIES } from '../colors';
import Chart, { axis, tip, tipHead, tooltip } from '../components/Chart';
import Globe from '../components/Globe';
import { VerdictText, YearStrip, headline } from '../components/Verdict';
import { Choice, Icon, Legend, Panel, Stat, Waiting } from '../components/ui';
import PlaceMap from '../map/PlaceMap';
import { compact, dateName, day, monthName, number } from '../format';
import { isLate, lateText } from '../late';
import { overviewNeeds } from '../needs';
import { trendOf, trendText } from '../trend';
import type { PageProps } from './types';

const sum = (rows: Bucket[], pick: (row: Bucket) => number | null) => rows.reduce((total, row) => total + (pick(row) ?? 0), 0);

export default function Overview({ selection, regions, status, version, open, outline, frame }: PageProps) {
  const [view, setView] = useState<'one' | 'raw'>('one');
  const query = areaQuery(selection);
  const last = status.regions.flatMap(region => Object.values(region.sensors).map(item => item!.last)).sort().reverse()[0];
  const needs = overviewNeeds(selection, last), short = needs.short;
  const monthly = useApi<Series>(needs.monthly, version);
  const history = useApi<Series>(needs.history, version);
  const comparison = useApi<Comparison>(needs.comparison, version);
  const seasons = useApi<Seasons>(needs.seasons, version);
  const model = useApi<{ model: Model | null }>(needs.model, version);
  const rows = monthly.data?.series ?? [];
  const years = useMemo(() => (history.data?.series ?? []).filter(row => row.complete), [history.data]);
  const frp = sum(rows, row => row.frp_sum_mw) / Math.max(1, sum(rows, row => row.frp_observation_count));
  const ratios = Object.values(model.data?.model?.sources ?? {}).filter(source => source.calibrated).map(source => source.viirs_per_modis!);
  const now = comparison.data;
  const season = seasons.data?.seasons[0];
  const name = selection.polygon ? 'the drawn area' : selection.bbox ? 'the selected rectangle' : selection.state ? selection.state : regions.find(region => region.code === selection.region)?.name ?? (status.whole_world ? 'the world' : 'all imported countries');

  const trend = useMemo(() => trendOf(years.filter(row => row.harmonized != null).map(row => ({ year: Number(row.period_start.slice(0, 4)), value: row.harmonized! }))), [years]);
  const late = [...years].reverse().find(row => isLate(row.period_start, row.modis, row.harmonized));

  // Who chooses many years asks how they change, so that answer stands beside the one about the last month.
  const many = Number(selection.end.slice(0, 4)) - Number(selection.start.slice(0, 4)) >= 9;

  // Mark the year in which a new satellite joins the ones that are there already.
  const chosen = regions.filter(region => !selection.region || region.code === selection.region);
  const joined = arrivals(status.records.slice(2).filter(record => chosen.some(region => region.sensors[record.source])), years.map(row => row.period_start.slice(0, 4)));
  const marks = { silent: true, symbol: 'none', animation: false, lineStyle: { color: INK.quiet, type: 'solid', width: 1 }, label: { color: INK.normal, fontSize: 11, position: 'end' },
    data: joined.map(({ year, name, row }) => ({ xAxis: year, label: { formatter: name, distance: [0, 5 + row * 15] } })) };
  const yearsOption = useMemo(() => ({
    grid: { left: 8, right: 34, top: 26 + 15 * Math.max(0, ...joined.map(item => item.row)), bottom: 4, containLabel: true },
    tooltip: { ...tooltip, formatter: (items: { dataIndex: number }[]) => {
      const row = years[items[0].dataIndex];
      return tipHead(row.period_start.slice(0, 4)) + tip(SERIES.harmonized, 'On one scale', number(row.harmonized))
        + tip(SERIES.modis, 'MODIS, as reported', number(row.modis)) + tip(SERIES.viirs, 'VIIRS, as reported', number(row.viirs));
    } },
    xAxis: { type: 'category', data: years.map(row => row.period_start.slice(0, 4)), ...axis, splitLine: { show: false } },
    yAxis: { type: 'value', ...axis, axisLine: { show: false }, axisLabel: { ...axis.axisLabel, formatter: (value: number) => compact(value) } },
    series: view === 'one'
      ? [{ type: 'bar', data: years.map(row => row.harmonized), barMaxWidth: 22, markLine: marks, itemStyle: { color: SERIES.harmonized, borderRadius: [4, 4, 0, 0] } }]
      : [{ type: 'bar', stack: 'raw', data: years.map(row => row.modis), barMaxWidth: 22, markLine: marks, itemStyle: { color: SERIES.modis } },
        { type: 'bar', stack: 'raw', data: years.map(row => row.viirs), barMaxWidth: 22, itemStyle: { color: SERIES.viirs, borderRadius: [4, 4, 0, 0], borderColor: INK.panel, borderWidth: 1 } }],
  }), [years, view, JSON.stringify(joined)]);

  const monthlyOption = useMemo(() => ({
    grid: { left: 8, right: 14, top: 14, bottom: 4, containLabel: true },
    tooltip: { ...tooltip, formatter: (items: { dataIndex: number }[]) => {
      const row = rows[items[0].dataIndex];
      return tipHead((short ? day(row.period_start) : monthName(row.period_start)) + (row.complete ? '' : ` · ${row.covered_days} days`)) + tip(SERIES.harmonized, 'On one scale', number(row.harmonized, 1))
        + tip(SERIES.modis, 'MODIS', number(row.modis)) + tip(SERIES.viirs, 'VIIRS', number(row.viirs));
    } },
    xAxis: { type: 'category', data: rows.map(row => short ? String(Number(row.period_start.slice(8))) : monthName(row.period_start)), ...axis, splitLine: { show: false } },
    yAxis: { type: 'value', ...axis, axisLine: { show: false }, axisLabel: { ...axis.axisLabel, formatter: (value: number) => compact(value) } },
    series: [{ type: 'bar', data: rows.map(row => row.harmonized), barMaxWidth: 26, barCategoryGap: '22%', itemStyle: { color: SERIES.harmonized, borderRadius: [4, 4, 0, 0] } }],
  }), [rows, short]);

  return <>
    <section className="scene">
      <Globe query={query} frame={frame} label={`Globe with the fire detections of ${name}`} />
      <div className="scene-text">
        {now?.available ? <>{selection.state && <span className="scene-place">{selection.state}</span>}<h1>{headline(now)}</h1>
          <VerdictText comparison={now} />
          {trend && many && <p className="scene-trend"><b>Over the years.</b> {trendText(trend)}</p>}
          {season && <p className="scene-season">The main fire season usually runs from {dateName(season.start.usual)} to {dateName(season.end.usual)} and is busiest around {dateName(season.peak.usual)}.{season.open_now && !needs.earlier ? ' Its dates are open now.' : ''}</p>}
          <div className="scene-actions"><button className="button" onClick={() => open('map')}>Open the map<Icon name="right" size={15} /></button>
            <button className="button quiet" onClick={() => open('calendar')}>See every day since {years[0]?.period_start.slice(0, 4) ?? 'the start'}</button></div></>
          : <><h1>One fire record from two generations of satellites</h1><Waiting resource={comparison} /></>}
      </div>
      {now?.available && <div className="scene-strip"><YearStrip comparison={now} /><button className="link" onClick={() => open('compare')}>Compare any month<Icon name="right" size={14} /></button></div>}
    </section>
    <div className="stats">
      <Stat label="On one scale" color={SERIES.harmonized} value={rows.length ? number(sum(rows, row => row.harmonized)) : '–'} note={`${day(selection.start)} to ${day(selection.end)}`} />
      <Stat label="MODIS, as reported" color={SERIES.modis} value={rows.length ? number(sum(rows, row => row.modis)) : '–'} note={selection.start > '2026-11-30' ? 'Aqua alone, 1 km. Terra stopped on 1 December 2026' : selection.end > '2026-11-30' ? 'Terra and Aqua, 1 km. Aqua alone since 1 December 2026' : 'Terra and Aqua, 1 km'} />
      <Stat label="VIIRS, as reported" color={SERIES.viirs} value={rows.length ? number(sum(rows, row => row.viirs)) : '–'} note={ratios.length ? `Suomi NPP and NOAA-20, 375 m. Over all places, one of them reports about ${(ratios.reduce((a, b) => a + b) / ratios.length).toFixed(1)} for each one of MODIS. Here it can be different` : 'Suomi NPP and NOAA-20, 375 m'} />
      <Stat label="Mean fire power" value={rows.length && frp ? `${number(frp, 1)} MW` : '–'} note="Per detection, both sensors mixed. Not made for comparing years" />
    </div>
    <Panel title={`Where it burned in ${name}`} note="The brighter, the more fire. Zoom in, and the colour becomes a honeycomb and then single hot spots, with rivers, towns, streets and buildings around them.">
      <PlaceMap query={query} frame={frame} outline={outline} country={selection.region} skyKey={status.maptiler_key} label={`Map of the fire in ${name}`} />
    </Panel>
    <div className="pair">
      <Panel picture title={years.length ? `One record since ${years[0].period_start.slice(0, 4)}` : 'One record'} note={view === 'one' ? 'Complete years, counted on one scale' : 'Simply added up. The jumps are new satellites, not more fire'}
        action={<Choice label="How to count" value={view} onChange={setView} options={[{ value: 'one', label: 'One scale' }, { value: 'raw', label: 'As reported' }]} />}
        table={{ columns: ['Year', 'One scale', 'MODIS', 'VIIRS'], rows: years.map(row => [row.period_start.slice(0, 4), number(row.harmonized), number(row.modis), number(row.viirs)]) }}>
        {years.length ? <Chart option={yearsOption} height={230} label="Detections per year" /> : <Waiting resource={history} empty="No complete year is stored yet." />}
        {view === 'one' && trend && (!many || late) && <p className="after-table">{!many && trendText(trend)}{late && ` In ${late.period_start.slice(0, 4)} ${lateText(late.modis!, late.harmonized!)}`}</p>}
        {view === 'raw' && <Legend items={[{ color: SERIES.modis, label: 'MODIS' }, { color: SERIES.viirs, label: 'VIIRS' }]} />}
      </Panel>
      <Panel picture title={short ? 'Day by day' : 'Month by month'} note={`${day(selection.start)} to ${day(selection.end)}, on one scale`}
        table={{ columns: [short ? 'Day' : 'Month', 'One scale', 'MODIS', 'VIIRS', 'Days'], rows: rows.map(row => [short ? day(row.period_start) : monthName(row.period_start), number(row.harmonized, 1), number(row.modis), number(row.viirs), row.covered_days]) }}>
        {rows.length ? <Chart option={monthlyOption} height={230} label="Detections per month in the chosen period" /> : <Waiting resource={monthly} />}
      </Panel>
    </div>
  </>;
}
