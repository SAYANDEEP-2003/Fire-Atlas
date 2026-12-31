import { useMemo } from 'react';
import { INK } from '../colors';
import { compact, number } from '../format';
import Chart, { axis, tip, tipHead, tooltip } from './Chart';
import { Legend, Panel } from './ui';

export type Mission = 'Terra' | 'Aqua' | 'Suomi NPP' | 'NOAA-20';
export interface SatelliteCounts { satellites: { name: string; camera: string; days: number; months: [string, number][] }[]; aqua_per_terra: number | null }
export const MISSIONS: { name: Mission; camera: 'MODIS' | 'VIIRS'; about: string; ended?: string; color: string }[] = [
  { name: 'Terra', camera: 'MODIS', about: 'in space since December 1999', ended: 'stopped on 1 December 2026', color: '#8f8bff' }, { name: 'Aqua', camera: 'MODIS', about: 'in space since May 2002', color: '#d6b4ff' },
  { name: 'Suomi NPP', camera: 'VIIRS', about: 'in space since October 2011', ended: 'stopped sending data after 1 November 2026', color: '#1fa98f' }, { name: 'NOAA-20', camera: 'VIIRS', about: 'in space since November 2017', color: '#a5e6c9' }];

/** Adds up the months of every year in which the satellite was there from January to December. */
function fullYears(months: [string, number][]): Map<number, number> {
  const years = new Map<number, [number, number]>();
  for (const [month, count] of months.slice(1)) { const year = Number(month.slice(0, 4)), now = years.get(year) ?? [0, 0]; years.set(year, [now[0] + count, now[1] + 1]); }
  return new Map([...years].filter(([, [, known]]) => known === 12).map(([year, [sum]]) => [year, sum]));
}
/** Every satellite by itself: the two MODIS ones beside the two VIIRS ones, each pair on its own height. */
export default function Satellites({ data, chosen, partly, why }: { data: SatelliteCounts; chosen: Mission; partly: boolean; why: (satellite: Mission, count: number) => string }) {
  const charts = useMemo(() => (['MODIS', 'VIIRS'] as const).map(camera => {
    const list = MISSIONS.filter(item => item.camera === camera).map(item => ({ ...item, years: fullYears(data.satellites.find(one => one.name === item.name)?.months ?? []) }));
    const all = data.satellites.flatMap(item => [...fullYears(item.months).keys()]), first = Math.min(...all), years = Array.from({ length: Math.max(...all) - first + 1 }, (_, i) => first + i);
    return { camera, list, option: {
      animation: false, grid: { left: 8, right: 16, top: 14, bottom: 4, containLabel: true },
      tooltip: { ...tooltip, formatter: (items: { dataIndex: number }[]) => { const year = years[items[0].dataIndex]; return tipHead(String(year)) + list.map(item => tip(item.color, item.name, item.years.has(year) ? number(item.years.get(year)) : 'no full year')).join(''); } },
      xAxis: { type: 'category', data: years.map(String), boundaryGap: false, ...axis, splitLine: { show: false }, axisLabel: { ...axis.axisLabel, hideOverlap: true } },
      yAxis: { type: 'value', ...axis, axisLine: { show: false }, axisLabel: { ...axis.axisLabel, formatter: (value: number) => compact(value) } },
      series: list.map(item => ({ type: 'line', data: years.map(year => item.years.get(year) ?? null), symbol: 'circle', symbolSize: item.name === chosen ? 8 : 5, itemStyle: { color: item.color }, z: item.name === chosen ? 6 : 3, lineStyle: { color: item.color, width: item.name === chosen ? 3 : 1.6 } })),
    } };
  }), [data, chosen]);
  return <Panel picture title="The four satellites, each by itself" note={`Hot spots in each full year, as each satellite reported them${partly ? ', for the whole country' : ''}. Both charts cover the same years, and each has its own height.`}>
    <div className="pair">{charts.map(({ camera, list, option }) => <div key={camera}><h3 className="report-head">{camera} <span style={{ color: INK.quiet }}>{camera === 'MODIS' ? 'squares of about 1 km' : 'squares of about 375 m'}</span></h3>
      <Chart option={option} height={230} label={`Hot spots per year from ${list.map(item => item.name).join(' and ')}`} /><Legend items={list.map(item => ({ color: item.color, label: item.name, kind: 'line' as const }))} />
      {list.filter(item => !item.years.size).map(item => <p className="after-table" key={item.name}>No line for {item.name}. {why(item.name, data.satellites.find(one => one.name === item.name)?.days ?? 0)}</p>)}</div>)}</div>
  </Panel>;
}
