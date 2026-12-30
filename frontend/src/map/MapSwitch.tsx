import type { Measure } from '../api';
import { SERIES } from '../colors';
import type { MapView } from './basemap';

const FIRE: { value: Measure; label: string }[] = [{ value: 'harmonized', label: 'One scale' }, { value: 'modis', label: 'MODIS' }, { value: 'viirs', label: 'VIIRS' }];
const VIEWS: { value: MapView; label: string; about: string }[] = [{ value: 'normal', label: 'Normal', about: 'Regions, rivers and roads' }, { value: 'satellite', label: 'Satellite', about: 'From space, with the same roads and names' }];

/** Which camera's fire the map shows. */
export default function MapSwitch({ measure, onMeasure, points = false }: { measure: Measure; onMeasure: (measure: Measure) => void; points?: boolean }) {
  return <div className="map-switch"><div role="group" aria-label="Fire from"><span>Fire</span>{FIRE.map(item => <button key={item.value} aria-pressed={measure === item.value} onClick={() => onMeasure(item.value)}><i style={{ background: SERIES[item.value] }} />{points && item.value === 'harmonized' ? 'Both' : item.label}</button>)}</div></div>;
}
/** What lies under the fire. It stands in the Layers panel of every map. */
export function ViewChoice({ view, onView }: { view: MapView; onView: (view: MapView) => void }) {
  return <fieldset><legend>Map</legend><div className="views">{VIEWS.map(item => <button type="button" key={item.value} className={`view-${item.value}`} aria-pressed={view === item.value} onClick={() => onView(item.value)}><i aria-hidden="true" /><b>{item.label}</b><small>{item.about}</small></button>)}</div></fieldset>;
}
