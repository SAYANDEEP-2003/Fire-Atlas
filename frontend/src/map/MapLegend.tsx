import type { Measure } from '../api';
import { DIVERGING, RAMPS, SERIES, rampColor, type RampName } from '../colors';
import { number } from '../format';
import type { MapMode, Seen } from './FireMap';

const faded = (color: string, part: number) => color.replace('rgb(', 'rgba(').replace(')', `,${(.22 + .74 * part).toFixed(2)})`);
export default function MapLegend({ mode, measure, ramp, seen, zoom = 0 }: { mode: MapMode; measure: Measure; ramp: RampName; seen: Seen; zoom?: number }) {
  if (mode === 'points' || (mode === 'density' && zoom > 6.7)) return <div className="map-legend">
    <span className="legend-row"><i className="dot" style={{ background: SERIES.modis }} />MODIS<i className="dot" style={{ background: SERIES.viirs }} />VIIRS</span>
    <small>{seen.shownOf > seen.shown && measure === 'harmonized' ? `An even sample: ${number(seen.shown)} of ${seen.about ? 'about ' : ''}${number(seen.shownOf)} hot spots` : `${number(seen.shown)} hot spots`}{seen.inView ? ' in view' : ''}. Larger dots give off more heat.</small>
  </div>;
  const steps = [0, .2, .4, .6, .8, 1];
  const colors = mode === 'density' ? steps.map(part => faded(rampColor(RAMPS[ramp].stops, .1 + .9 * part), part)) : steps.map(part => faded(rampColor(DIVERGING, part), Math.abs(part - .5) * 2));
  return <div className="map-legend">
    <div className="ramp" style={{ background: `linear-gradient(90deg, ${colors.join(',')})` }} />
    <div className="ramp-ends">{mode === 'density' ? <><span>Little fire</span><span>Much fire</span></> : <><span>Less than usual</span><span>More</span></>}</div>
    <small>{mode === 'density' ? `${measure === 'harmonized' ? 'Fire on the common scale' : `${measure.toUpperCase()} detections`}${zoom < 5.2 ? '. The brighter, the more' : ', per honeycomb cell'}` : 'Against the median of earlier years'}</small>
  </div>;
}
