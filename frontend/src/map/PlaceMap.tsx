import { useState } from 'react';
import type { Bounds, Measure } from '../api';
import { Icon } from '../components/ui';
import { useOutside } from '../outside';
import type { MapView } from './basemap';
import FireMap, { type Seen } from './FireMap';
import MapLegend from './MapLegend';
import MapSwitch, { ViewChoice } from './MapSwitch';

/** The map inside a page. It opens on the area, and shows rivers, cities, roads and at last streets and buildings as one zooms in. */
export default function PlaceMap({ query, frame, outline, country, label, skyKey, tall = 460 }: {
  query: string; frame: Bounds | null; outline: [number, number][][] | null; country: string | null; label: string; skyKey?: string | null; tall?: number;
}) {
  const [measure, setMeasure] = useState<Measure>('harmonized');
  const [view, setView] = useState<MapView>('normal');
  const [zoom, setZoom] = useState(4), [seen, setSeen] = useState<Seen>({ shown: 0, shownOf: 0, inView: true });
  const [open, setOpen] = useState(false), panel = useOutside<HTMLElement>(open, () => setOpen(false));
  return <div className="place-map" style={{ height: tall }}>
    <FireMap small mode="density" measure={measure} ramp="ember" query={query} inside={frame} frame={frame ?? [-170, -55, 170, 72]} chosen={outline} country={country} view={view} label={label} skyKey={skyKey} onZoom={setZoom} onSeen={setSeen} />
    <MapSwitch measure={measure} onMeasure={setMeasure} />
    <button className="place-layers" aria-expanded={open} onClick={() => setOpen(!open)}><Icon name="layers" size={16} />Layers</button>
    {open && <aside className="map-side" aria-label="Layers" ref={panel}><ViewChoice view={view} onView={setView} /></aside>}
    <div className="map-bottom"><MapLegend mode="density" measure={measure} ramp="ember" seen={seen} zoom={zoom} /></div>
  </div>;
}
