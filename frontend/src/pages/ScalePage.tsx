import { useMemo, useState } from 'react';
import Satellites, { MISSIONS, type Mission, type SatelliteCounts } from '../components/Satellites';
import { areaQuery, link, useApi, type Model, type Scores, type Series } from '../api';
import { INK, SERIES } from '../colors';
import Chart, { axis, tip, tipHead, tooltip } from '../components/Chart';
import Records from '../components/Records';
import Scorecard from '../components/Scorecard';
import { Legend, Panel, Stat, Waiting } from '../components/ui';
import { compact, day, monthName, number, signed } from '../format';
import type { PageProps } from './types';

const percent = (value: number | undefined) => value == null ? '–' : `${number(value, 1)}%`;

export default function ScalePage({ selection, version, status }: PageProps) {
  const resource = useApi<{ model: Model | null }>(link('/harmonization'), version);
  const monthly = useApi<Series>(link('/series', `${areaQuery(selection, false)}&period=month`), version);
  const model = resource.data?.model;
  const [wanted, setWanted] = useState<Mission>('Terra');
  const single = useApi<SatelliteCounts>(link('/satellites', areaQuery(selection, false)), version);
  const yardstick = wanted === 'Terra' || wanted === 'Aqua', satellite = wanted === 'Suomi NPP' ? 'snpp' : 'noaa20';
  const facts = model?.sources[satellite];
  const check = facts?.validation;
  const name = satellite === 'snpp' ? 'Suomi NPP' : 'NOAA-20';
  const rows = useMemo(() => (monthly.data?.series ?? []).filter(row => row.complete), [monthly.data]);
  const months = useMemo(() => check?.months ?? [], [check]);
  const value = { type: 'value', ...axis, axisLine: { show: false }, axisLabel: { ...axis.axisLabel, formatter: (n: number) => compact(n) } };

  const testOption = useMemo(() => ({
    grid: { left: 8, right: 30, top: 16, bottom: 4, containLabel: true },
    tooltip: { ...tooltip, formatter: (items: { dataIndex: number }[]) => {
      const row = months[items[0].dataIndex];
      return tipHead(monthName(row.month)) + tip(SERIES.modis, 'MODIS really reported', number(row.observed)) + tip(SERIES.harmonized, 'Worked out from VIIRS', number(row.fire_atlas));
    } },
    xAxis: { type: 'category', data: months.map(row => monthName(row.month)), boundaryGap: false, ...axis, splitLine: { show: false } }, yAxis: value,
    series: [{ type: 'line', data: months.map(row => row.observed), symbol: 'none', lineStyle: { color: SERIES.modis, width: 2 } },
      { type: 'line', data: months.map(row => row.fire_atlas), symbol: 'none', lineStyle: { color: SERIES.harmonized, width: 2 } }],
  }), [months]);
  const recordOption = useMemo(() => {
    const names = rows.map(row => monthName(row.period_start)), x = { type: 'category', data: names, boundaryGap: false, ...axis, splitLine: { show: false } };
    return {
      grid: [{ left: 52, right: 30, top: 14, height: 190 }, { left: 52, right: 30, top: 246, height: 110 }], axisPointer: { link: [{ xAxisIndex: 'all' }] },
      tooltip: { ...tooltip, formatter: (items: { dataIndex: number }[]) => {
        const row = rows[items[0].dataIndex];
        return tipHead(monthName(row.period_start)) + tip(SERIES.harmonized, 'On one scale', number(row.harmonized)) + tip(SERIES.modis, 'MODIS, as reported', number(row.modis)) + tip(SERIES.viirs, 'VIIRS, as reported', number(row.viirs));
      } },
      xAxis: [{ ...x, gridIndex: 0 }, { ...x, gridIndex: 1 }], yAxis: [{ ...value, gridIndex: 0 }, { ...value, gridIndex: 1, splitNumber: 3 }],
      // One scale is the wide pale line, so that the thin MODIS line stays visible where both run together.
      series: [{ type: 'line', data: rows.map(row => row.harmonized), symbol: 'none', lineStyle: { color: SERIES.harmonized, width: 6, opacity: .5 } },
        { type: 'line', data: rows.map(row => row.modis), symbol: 'none', z: 5, lineStyle: { color: '#b3b0ff', width: 1.700 } },
        { type: 'line', data: rows.map(row => row.viirs), xAxisIndex: 1, yAxisIndex: 1, symbol: 'none', lineStyle: { color: SERIES.viirs, width: 1.700 } }],
    };
  }, [rows]);

  const mine = single.data?.satellites.find(item => item.name === wanted), since = '2002-07', sumOf = (name: string, from = '') => single.data?.satellites.find(item => item.name === name)?.months.reduce((sum, [month, n]) => month >= from ? sum + n : sum, 0) ?? 0;
  const both = sumOf('Terra', since) + sumOf('Aqua', since);
  if (!model || !facts) return <Panel title="One scale for both sensors"><Waiting resource={resource} empty="Import some data first." /></Panel>;
  const line = (label: string, monthlyScore: Scores | null | undefined, zoneScore: Scores | null | undefined) => <tr><th scope="row">{label}</th>
    <td>{percent(monthlyScore?.typical_error_percent)}</td><td>{signed(monthlyScore?.bias_percent, 1)}</td><td>{number(monthlyScore?.kge, 2)}</td><td>{percent(zoneScore?.typical_error_percent)}</td></tr>;
  const silent = Object.entries(model.silent_days ?? {});
  return <>
    <div className="sat-choice" role="group" aria-label="Satellite">{(['MODIS', 'VIIRS'] as const).map(camera => <div key={camera}><span><i style={{ background: SERIES[camera === 'MODIS' ? 'modis' : 'viirs'] }} />{camera}</span>
      <div>{MISSIONS.filter(item => item.camera === camera).map(item => <button key={item.name} aria-pressed={wanted === item.name} onClick={() => setWanted(item.name)}><b>{item.name}</b><small>{item.about}</small>{item.ended && <small className="is-over">{item.ended}</small>}</button>)}</div></div>)}</div>
    {wanted === 'Suomi NPP' && <div className="notice"><p><b>Suomi NPP stopped sending data after 1 November 2026.</b> NASA <a href="https://www.earthdata.nasa.gov/news/blog/transitioning-from-suomi-npp-viirs-omps-what-firms-users-need-know" target="_blank" rel="noreferrer">ended its data</a> the next day, so no later data is available from it. NOAA-20 carries the same camera and goes on.</p></div>}
    {yardstick ? <div className="stats">
      <Stat label={`Hot spots from ${wanted}`} color={SERIES.modis} value={mine ? number(mine.months.reduce((sum, item) => sum + item[1], 0)) : '–'} note={mine ? `On ${number(mine.days)} days since ${monthName(`${mine.months[0][0]}-01`)}` : undefined} />
      <Stat label="Share of all MODIS hot spots" value={both ? `${number(sumOf(wanted, since) / both * 100)}%` : '–'} note="Since both MODIS satellites fly, July 2002" />
      <Stat label="One hot spot counts as" value="1" note="MODIS is the scale itself, so nothing is converted" />
      {wanted === 'Terra' ? <Stat label="Before Aqua, raised about" value={model.terra_only_scaled && model.terra_single_ratio ? `${number(model.terra_single_ratio, 1)} times` : 'Not yet'} note={`Until ${day(model.terra_only_until)} only Terra was flying${model.terra_only_scaled ? '' : '. This figure needs the years 2003 to 2007, which are not loaded yet'}`} />
        : <Stat label="Hot spots per one from Terra" value={single.data ? number(single.data.aqua_per_terra, 1) : '–'} note="Aqua passes in the early afternoon, when more burns" />}
    </div> : <div className="stats">
      <Stat label={`${name} per MODIS detection`} value={facts.viirs_per_modis ? number(facts.viirs_per_modis, 1) : '–'} note="Before counting on one scale" />
      <Stat label="Typical monthly error" value={percent(check?.monthly.fire_atlas?.typical_error_percent)} note={check ? 'All places together, on years that were left out' : 'Not tested yet'} />
      <Stat label="Bias" value={signed(check?.monthly.fire_atlas?.bias_percent, 1)} note="All places together. 0% would be neither high nor low" />
      <Stat label="Days seen by both" value={number(facts.overlap_days)} note={facts.calibration_years.length ? `${facts.calibration_years[0]} to ${facts.calibration_years[facts.calibration_years.length - 1]}` : 'None yet'} />
    </div>}
    {single.data && <Satellites data={single.data} chosen={wanted} partly={Boolean(selection.state || selection.bbox || selection.polygon)} />}
    {!model.calibrated && <div className="notice">The two sensors do not share enough days in the store, so VIIRS counts cannot be converted yet. The scale is worked out once 2018 to 2022 is loaded.</div>}
    {model.drift_years_used && <div className="notice">These factors use years after 2022, when the MODIS satellites were drifting. They become steadier once 2018 to 2022 is loaded.</div>}
    {status.synthetic && <div className="notice">These results test the method on made-up data. They say nothing about its accuracy on real NASA data.</div>}
    {facts.scorecard && <Scorecard card={facts.scorecard} name={name} />}
    <Panel title="When each instrument began, and when its fire record begins" note="The ring is the launch, and the dot is the camera’s first picture. The bar is NASA’s fire record, which starts some months later. Its bright part is stored here."><Records status={status} region={selection.region ?? status.regions[0]?.code ?? null} />
      {silent.length > 0 && <p className="after-table">Left out because the satellite was silent while others saw fire: {silent.map(([name, days]) => `${name} on ${number(days)} days`).join(', ')}. Silence is not counted as “no fire”.</p>}</Panel>
    <Panel picture title="What the sensors report, and the single record made from them" note="Complete months. MODIS and one scale on top, VIIRS below on its own height, because it reports several times as many"
      table={{ columns: ['Month', 'One scale', 'MODIS', 'VIIRS'], rows: rows.map(row => [monthName(row.period_start), number(row.harmonized), number(row.modis), number(row.viirs)]) }}>
      {rows.length ? <Chart option={recordOption} height={388} label="MODIS, VIIRS and the merged record per month" /> : <Waiting resource={monthly} />}
      <Legend items={[{ color: '#b3b0ff', label: 'MODIS, Terra and Aqua together', kind: 'line' }, { color: SERIES.harmonized, label: 'One scale', kind: 'band' }, { color: SERIES.viirs, label: 'VIIRS, Suomi NPP and NOAA-20 together', kind: 'line' }]} />
    </Panel>
    {check && <div className="pair">
      <Panel picture="" title="The test" note={`Each year was left out, then worked out from ${name} alone`}
        table={{ columns: ['Month', 'MODIS reported', 'From VIIRS', 'With one ratio'], rows: months.map(row => [monthName(row.month), number(row.observed), number(row.fire_atlas), number(row.single_ratio)]) }}>
        <Chart option={testOption} height={240} label="MODIS as reported and as worked out from VIIRS" />
        <Legend items={[{ color: SERIES.modis, label: 'MODIS really reported', kind: 'line' }, { color: SERIES.harmonized, label: 'Worked out from VIIRS', kind: 'line' }]} />
      </Panel>
      <Panel title="Against simpler methods" note="Lower errors are better; for KGE, 1 is perfect">
        <table className="scores"><thead><tr><th scope="col">Method</th><th scope="col">Monthly error</th><th scope="col">Bias</th><th scope="col">KGE</th><th scope="col">Error per 2° zone</th></tr></thead><tbody>
          {line('Fire Atlas', check.monthly.fire_atlas, check.zone_monthly.fire_atlas)}
          {line('One ratio everywhere', check.monthly.single_ratio, check.zone_monthly.single_ratio)}
          {line('No conversion', check.monthly.no_conversion, check.zone_monthly.no_conversion)}
        </tbody></table>
        <p className="after-table">In nine months out of ten, the monthly total was within {percent(check.monthly_error_p90 == null ? undefined : check.monthly_error_p90 * 100)} of what MODIS reported.</p>
      </Panel>
    </div>}
    <Panel title="How it works">
      <ol className="steps">
        <li><b>Compare the sensors where they overlap.</b> VIIRS sees smaller fires, so it reports more. Fire Atlas works out how much more for each VIIRS satellite, 2° zone, month and day or night pass, from days that both sensors saw{model.modis_used_until ? ` up to ${day(model.modis_used_until)}` : ''}.</li>
        <li><b>Steady the small numbers.</b> Where a zone has few detections, its factor leans on the averages for that zone and that month.</li>
        <li><b>Merge.</b> A day seen by several satellites gives one best estimate, so another satellite adds certainty and not fires. A day seen by VIIRS alone is converted, and a day seen by MODIS alone is kept.</li>
        <li><b>Fix both ends of the record.</b> {model.terra_only_scaled ? `Before ${day(model.terra_only_until)} only Terra was flying, so those days are scaled up.` : 'The years with Terra alone are not scaled yet, because 2003 to 2007 are not loaded yet.'} After 2022 the MODIS satellites drift, so VIIRS leads.</li>
      </ol>
      <p className="after-table">The common scale is MODIS-equivalent detections: what Terra and Aqua together would have reported. <span style={{ color: INK.quiet }}>A detection is a satellite observation, not a separate fire.</span></p>
    </Panel>
    <Panel title="Where the rest comes from" note="The weather, the news and the flame on the page of a day">
      <ul className="steps">
        <li><b>Weather.</b> NASA POWER, and Open-Meteo for hours and for the newest days.</li>
        <li><b>News.</b> Newspapers of the world, found by the GDELT Project, and large fires listed by NASA (EONET) and by Copernicus, the Earth observation programme of the European Union.</li>
        <li><b>The flame.</b> It is a chatbot. Your question and the figures of that page go to a computer model at Groq, which writes the answer and can make mistakes. When you speak, your browser turns your speech into text, and nothing is sent before you press send. Please leave out anything personal.</li>
      </ul>
    </Panel>
  </>;
}
