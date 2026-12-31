import type { Comparison } from '../api';
import { MONTHS, number, signed } from '../format';
import { countedLess, lateText } from '../late';

const NOW = { record_high: 'has the most fire on record', well_above: 'has far more fire than usual', above: 'has more fire than usual',
  normal: 'is close to normal', below: 'has less fire than usual', well_below: 'has far less fire than usual',
  record_low: 'has the least fire on record', unknown: 'needs more history to compare' };
const THEN = { record_high: 'had the most fire on record', well_above: 'had far more fire than usual', above: 'had more fire than usual',
  normal: 'was close to normal', below: 'had less fire than usual', well_below: 'had far less fire than usual',
  record_low: 'had the least fire on record', unknown: 'needs more history to compare' };

/** The answer first: is this month unusual? */
export function headline(comparison: Comparison): string {
  const when = `${MONTHS[comparison.month - 1]} ${comparison.year}${comparison.complete ? '' : ' so far'}`;
  const says = (comparison.complete ? THEN : NOW)[comparison.level];
  // Where MODIS sees far more than the scale, a low scale is no proof of less fire, so the sentence only speaks of what was counted.
  return `${when} ${comparison.later_fires ? countedLess(says) : says}`;
}

/** How far from usual, and whether the difference is larger than what converting between the sensors can explain. */
export function VerdictText({ comparison }: { comparison: Comparison }) {
  if (comparison.difference_percent == null || !comparison.baseline) return <p>At least five other years are needed for a comparison.</p>;
  const error = comparison.conversion_error_percent;
  return <p><b>{signed(comparison.difference_percent)}</b> against the median of {comparison.baseline.n} other years, with MODIS and VIIRS counted on one scale.
    {error != null && (comparison.clear ? ` That is clearly more than the ${number(error, 1)}% by which the scale is off in a typical month for an area of this size.`
      : ` The scale is off by ${number(error, 1)}% in a typical month for an area of this size, so read this difference with care.`)}
    {comparison.later_fires && ` ${lateText(comparison.later_fires.modis, comparison.value)}`}</p>;
}

/** Every year of this month as a dot, so the reader sees where the current one stands. */
export function YearStrip({ comparison }: { comparison: Comparison }) {
  const top = Math.max(...comparison.history.map(item => item.value), comparison.value, 1);
  const place = (value: number) => `${2 + value / top * 96}%`;
  return <div className="strip-box">
    <div className="strip" role="img" aria-label={`${comparison.history.length} other years, ${comparison.baseline ? `with a median of ${number(comparison.baseline.median)}` : 'too few to say what is usual'}. ${comparison.year}: ${number(comparison.value)}.`}>
      {comparison.baseline && <i className="strip-band" style={{ left: place(comparison.baseline.p25), right: `calc(100% - ${place(comparison.baseline.p75)})` }} />}
      {comparison.history.map(item => <i key={item.year} className="strip-dot" style={{ left: place(item.value) }} title={`${item.year}: ${number(item.value)}`} />)}
      {comparison.baseline && <span className="strip-median" style={{ left: place(comparison.baseline.median) }}><b>usual</b></span>}
      <i className="strip-now" style={{ left: place(comparison.value) }} title={`${comparison.year}: ${number(comparison.value)}`} />
    </div>
    <div className="strip-caption"><span><i className="strip-key now" />{MONTHS[comparison.month - 1]} {comparison.year}: {number(comparison.value)}</span><span><i className="strip-key" />The same {comparison.complete ? 'month' : 'days'} in each other year</span>{comparison.baseline && <span><i className="strip-key band" />Middle half</span>}</div>
  </div>;
}
