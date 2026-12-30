import { useState } from 'react';
import { Icon } from '../components/ui';
import { useOutside } from '../outside';
import type { MapFrom } from './basemap';

/** The "i" under plus and minus. It says where the map on the screen comes from. A second click, or a click outside, closes it. */
export default function MapSource({ sources, credit }: { sources: MapFrom[]; credit: boolean }) {
  const [open, setOpen] = useState(false), box = useOutside<HTMLDivElement>(open, () => setOpen(false));
  return <div ref={box}>
    <button type="button" className="map-source-button" aria-expanded={open} title="Where this map comes from" onClick={() => setOpen(!open)}><Icon name="info" size={18} /><span className="sr-only">Where this map comes from</span></button>
    {credit && !open && <a className="map-osm" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap</a>}
    {open && <div className="map-source-card" role="region" aria-label="Where this map comes from"><b>This view comes from</b>
      <dl>{sources.map(item => <div key={item.name}><dt>{item.what}</dt><dd><a href={item.link} target="_blank" rel="noreferrer">{item.name}</a> <span>{item.note}</span></dd></div>)}</dl></div>}
  </div>;
}
