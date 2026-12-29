import { useState } from 'react';
import type { AreaSize, Scorecard as Card, SizeScore } from '../api';
import { INK, SERIES } from '../colors';
import { number } from '../format';
import { Choice, Panel } from './ui';

const SIZES: { id: AreaSize; name: string; about: string }[] = [
  { id: 'country', name: 'Whole country', about: '' }, { id: '2', name: '2° square', about: 'about 220 km' }, { id: '1', name: '1° square', about: 'about 110 km' },
  { id: '0.5', name: '0.5° square', about: 'about 55 km' }, { id: '0.25', name: '0.25° square', about: 'about 28 km' }];
const span = (years: number[]) => years.length > 1 ? `${years[0]} to ${years[years.length - 1]}` : `${years[0]}`;

/** How far the scale can be trusted for an area of each size, beside two simpler methods and plain luck. */
export default function Scorecard({ card, name }: { card: Card; name: string }) {
  const [test, setTest] = useState<'left_out' | 'later_years'>('left_out');
  const later = card.later_years;
  const rows = SIZES.map(size => ({ ...size, score: card[test][size.id] })).filter((row): row is typeof row & { score: SizeScore } => Boolean(row.score));
  const most = Math.max(...rows.flatMap(row => [row.score.pixel_area_percent, row.score.single_ratio_percent, row.score.fire_atlas_percent]), 1) * 1.04;
  const at = (value: number) => `${value / most * 100}%`;
  return <Panel title={`How far to trust ${name} on the MODIS scale, by size of area`}
    note={test === 'left_out' ? 'Typical monthly error on years that were left out in turn. Shorter is better.' : `Factors from ${span(later.made_from)} only, then tested on ${span(later.tested_on)}. Shorter is better.`}
    action={<Choice label="Test" value={test} onChange={setTest} options={[{ value: 'left_out', label: 'Years left out' }, { value: 'later_years', label: 'Later years' }]} />}
    table={{ columns: ['Size of area', 'Fire Atlas', 'One ratio', 'Pixel area only', 'Chance alone'], rows: rows.map(({ name, score }) => [name, ...[score.fire_atlas_percent, score.single_ratio_percent, score.pixel_area_percent, score.chance_percent].map(value => `${number(value, 1)}%`)]) }}>
    <div className="trust">{rows.map(({ id, name, about, score }) => <div className="trust-row" key={id}
      title={`${name}: Fire Atlas ${number(score.fire_atlas_percent, 1)}%, one ratio ${number(score.single_ratio_percent, 1)}%, pixel area ${number(score.pixel_area_percent, 1)}%, chance ${number(score.chance_percent, 1)}%`}>
      <span><b>{name}</b><small>{about}</small></span>
      <div className="trust-track">
        <i className="trust-chance" style={{ width: at(score.chance_percent) }} />
        <i className="trust-bar" style={{ width: at(score.fire_atlas_percent) }} />
        <i className="trust-one" style={{ left: at(score.single_ratio_percent) }} />
        <i className="trust-pixel" style={{ left: at(score.pixel_area_percent) }} />
      </div>
      <strong>{number(score.fire_atlas_percent, 1)}%</strong></div>)}</div>
    <div className="legend"><span><i className="line" style={{ background: SERIES.harmonized }} />Fire Atlas</span><span><i className="trust-one is-key" />One ratio everywhere</span><span><i className="trust-pixel is-key" />Pixel area only</span><span><i className="band" style={{ background: '#2b3c50' }} />Chance alone, about</span></div>
    <p className="after-table">Small counts scatter, so even a perfect scale would miss by the pale part. <span style={{ color: INK.quiet }}>Trust the total of a country more than that of a district.</span></p>
  </Panel>;
}
