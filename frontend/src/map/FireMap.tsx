import { useEffect, useRef, useState } from 'react';
import type { Bounds, Measure } from '../api';
import type { RampName } from '../colors';
import type { MapView } from './basemap';
import type { Picture } from './DrawnMap';
import { once } from '../loading';

export type MapMode = 'density' | 'difference' | 'points';
export type Drawing = 'none' | 'rectangle' | 'polygon';
export type Shape = { bbox: Bounds } | { polygon: [number, number][] };
/** What the map says back about the hot spots that it shows. */
export interface Seen { shown: number; shownOf: number; inView: boolean; about?: boolean }
export interface MapProps {
  mode: MapMode; measure: Measure; ramp: RampName; view?: MapView; label: string;
  /** The place and the dates of the fire, as the addresses of the map take them. */
  query: string;
  /** Pieces outside these edges are not asked for. They hold no fire, because the query is about one place. */
  inside?: Bounds | null;
  /** The month that is compared with the usual. The map asks for it by itself. */
  unusual?: string | null;
  /** When several maps share their colours: whose brightest value counts, and which part of it. */
  bright?: { query: string; part: number };
  frame: Bounds | null; area?: { bbox?: Bounds; polygon?: [number, number][] };
  /** The outline of the chosen state. */
  chosen?: [number, number][][] | null;
  /** The code of the chosen country. */
  country?: string | null;
  drawing?: Drawing; onDrawn?: (shape: Shape) => void; onStudy?: (bbox: Bounds) => void;
  /** What a drawn area offers: to take it away, and to open it in the calendar. */
  onRemove?: () => void; onStudyArea?: () => void;
  /** No fire is asked for, because the reader has to draw an area first. */
  nothing?: boolean;
  onZoom?: (zoom: number) => void; onSeen?: (seen: Seen) => void; onBusy?: (busy: boolean) => void;
  steady?: { west: number; south: number }[]; resets?: number;
  /** Opens on the area and not on the globe. The page then scrolls past the map, and Ctrl and the wheel zoom it. */
  small?: boolean;
  skyKey?: string | null;
}

/** The map engine is large, so it comes with the first map and not with the page. */
const engine = () => once('map engine', () => import('./DrawnMap').then(found => found.default as Picture));

/** Waits for the map engine, and says so, before it draws the map. */
export default function FireMap(props: MapProps) {
  const here = useRef<HTMLDivElement>(null);
  const [near, setNear] = useState(!props.small || typeof IntersectionObserver === 'undefined');
  const [Drawn, setDrawn] = useState<Picture | null>(null);
  const [failed, setFailed] = useState(false);
  // A map lower down a page waits until the reader comes near it, so that the page itself opens quickly.
  useEffect(() => {
    if (near) return;
    const watch = new IntersectionObserver(entries => { if (entries.some(entry => entry.isIntersecting)) { watch.disconnect(); setNear(true); } }, { rootMargin: '500px 0px' });
    watch.observe(here.current!);
    return () => watch.disconnect();
  }, [near]);
  useEffect(() => {
    if (!near || Drawn || failed) return;
    let wanted = true;
    engine().then(found => { if (wanted) setDrawn(() => found); }, () => { if (wanted) setFailed(true); });
    return () => { wanted = false; };
  }, [near, failed]);
  if (Drawn) return <Drawn {...props} />;
  return <div className="map-box map-wait" role="status" ref={here}>
    {failed ? <><p>The map could not load. Check the connection.</p><button className="button small" onClick={() => setFailed(false)}>Try again</button></> : <><i className="ring" /><p>Loading the map…</p></>}
  </div>;
}
