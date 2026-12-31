import maplibregl, { type GeoJSONSource, type LayerSpecification, type Map as Engine, type Popup, type StyleSpecification } from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import { useEffect, useMemo, useRef, useState, type ComponentType } from 'react';
import { createPortal } from 'react-dom';
import { link, useApi, type Bounds, type DifferenceCell, type Measure, type Point } from '../api';
import { number } from '../format';
import { countryMap, waiting } from '../loading';
import { holds } from '../middle';
import { closeOutside } from '../outside';
import { BASE_BELOW, BASE_BORDERS, BASE_NAMES, BASE_SOURCES, LETTERS, SHARP_FROM, sharpArrived, sharpFailed, showView, sourcesOf, withoutMarble } from './basemap';
import MapSource from './MapSource';
import type { MapProps, Shape } from './FireMap';
import { EMPTY, REACH, around, cellAt, cellsOf, fireColor, honeycomb, pointOf, soft, softRamp, spots, unusual, unusualColor, type Features, type Top } from './fire';
import { NEAR_FROM, Pieces, SPOTS_FROM, levelsAt, reachOf, type Fire, type Sight } from './pieces';

export type Picture = ComponentType<MapProps>;
const NONE: Fire = { far: [], near: [], spots: [], shownOf: 0 };
const NO_CELLS: DifferenceCell[] = [];
const data = (): { type: 'geojson'; data: Features } => ({ type: 'geojson', data: EMPTY });

const STYLE: StyleSpecification = {
  version: 8,
  glyphs: LETTERS,
  sources: { ...BASE_SOURCES, soft: data(), cells: data(), steady: data(), points: data(), chosen: data(), area: data(), draw: data() },
  layers: [
    ...BASE_BELOW,
    // From far away the fire is one soft colour, denser where there is more of it.
    ...(['less', 'more'] as const).map(id => ({ id: `soft-${id}`, type: 'heatmap', source: 'soft', maxzoom: 6, filter: ['==', ['get', 'kind'], id], paint: { 'heatmap-weight': ['get', 'weight'], 'heatmap-intensity': 1,
      'heatmap-radius': ['interpolate', ['exponential', 2], ['zoom'], 0, REACH, 6, REACH * 64], 'heatmap-opacity': ['interpolate', ['linear'], ['zoom'], 4.7, .95, 5.7, 0] } }) as LayerSpecification),
    { id: 'cells', type: 'fill', source: 'cells', minzoom: 4.7, paint: { 'fill-color': ['get', 'color'], 'fill-opacity': ['get', 'strength'] } },
    { id: 'cell-lines', type: 'line', source: 'cells', minzoom: 5.3, maxzoom: 10, paint: { 'line-color': '#5f86a3', 'line-width': 1, 'line-opacity': ['interpolate', ['linear'], ['zoom'], 5.3, 0, 6.2, .55, 8.5, .3, 10, 0] } },
    { id: 'steady', type: 'line', source: 'steady', paint: { 'line-color': '#9fd8ff', 'line-width': ['interpolate', ['linear'], ['zoom'], 3, 1, 8, 2.2] } },
    ...BASE_BORDERS,
    { id: 'chosen', type: 'line', source: 'chosen', layout: { 'line-join': 'round' }, paint: { 'line-color': '#fffaf0', 'line-width': ['interpolate', ['linear'], ['zoom'], 3, 1.4, 9, 3] } },
    { id: 'points', type: 'circle', source: 'points', paint: {
      'circle-color': ['get', 'color'], 'circle-opacity': .82, 'circle-stroke-color': '#0b1521', 'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 6, 0, 8, 1],
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 2, ['+', 1.2, ['get', 'size']], 9, ['+', 3.5, ['*', 2, ['get', 'size']]], 15, ['+', 7, ['*', 4, ['get', 'size']]]] } },
    { id: 'area-fill', type: 'fill', source: 'area', paint: { 'fill-color': '#f3efe6', 'fill-opacity': .07 } },
    { id: 'area-line', type: 'line', source: 'area', paint: { 'line-color': '#f3efe6', 'line-width': 1.6 } },
    { id: 'draw-line', type: 'line', source: 'draw', paint: { 'line-color': '#f3efe6', 'line-width': 2 } },
    { id: 'draw-point', type: 'circle', source: 'draw', filter: ['==', ['geometry-type'], 'Point'], paint: { 'circle-radius': 5, 'circle-color': '#e8692a', 'circle-stroke-color': '#fff', 'circle-stroke-width': 1.5 } },
    ...BASE_NAMES,
  ],
};

const fade = (stops: [number, number][]) => ['interpolate', ['linear'], ['zoom'], ...stops.flatMap(([zoom, part]) => [zoom, ['*', part, ['get', 'strength']]])] as any;
const square = (west: number, south: number, east: number, north: number): [number, number][] => [[west, south], [east, south], [east, north], [west, north], [west, south]];
const lines = (rings: [number, number][][]): Features => ({ type: 'FeatureCollection', features: rings.map(ring => ({ type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: ring } })) });
const degrees = (value: number, plus: string, minus: string) => `${number(Math.abs(value), 2)}° ${value < 0 ? minus : plus}`;

/** The map itself. It asks for the fire piece by piece, and only for the side of the globe that faces the reader. */
export default function DrawnMap(props: MapProps) {
  const { mode, measure, ramp, view = 'normal', label, query, inside = null, unusual: month, bright, frame, area, chosen, country, drawing = 'none', steady, resets = 0, small = false, skyKey, nothing = false } = props;
  const box = useRef<HTMLDivElement>(null), engine = useRef<Engine | null>(null), popup = useRef<Popup | null>(null), pieces = useRef<Pieces | null>(null);
  const latest = useRef(props); latest.current = props;
  const corners = useRef<[number, number][]>([]);
  const [ready, setReady] = useState(false), [drawn, setDrawn] = useState(false), [problem, setProblem] = useState(''), [trouble, setTrouble] = useState(''), [open, setOpen] = useState(0), [sharp, setSharp] = useState(false), [closeUp, setCloseUp] = useState(false);
  // The place of the "i" button, under plus and minus, and what the map is made of at this zoom.
  const [corner] = useState(() => { const made = document.createElement('div'); made.className = 'maplibregl-ctrl map-source'; return made; }), [height, setHeight] = useState(0);
  const [fire, setFire] = useState<Fire>(NONE);
  const [close, setClose] = useState(false);           // whether the honeycomb is, or soon will be, in view

  const top = useApi<Record<Measure, Top>>(mode === 'density' ? link('/map/brightest', bright?.query ?? query) : null, 0, true);
  const compared = useApi<{ years: number[]; cells: DifferenceCell[] }>(mode === 'difference' && month ? link('/map/difference', month) : null, 0, true);
  // From far away, single hot spots are an even sample of the whole choice.
  const sample = useApi<{ points: Point[]; shown_of: number; exact?: boolean }>(mode === 'points' && !nothing ? link('/map/hotspots', query) : null, 0, true);
  const points = useMemo<Point[]>(() => {
    if (nothing) return [];
    const near = fire.spots.map(pointOf), all = mode === 'points' && !close ? sample.data?.points ?? [] : near;
    return measure === 'harmonized' ? all : all.filter(point => point.sensor.toLowerCase() === measure);
  }, [fire.spots, sample.data, mode, close, measure, nothing]);
  const strange = useMemo(() => mode === 'difference' ? unusual(compared.data?.cells ?? NO_CELLS, close) : null, [mode, compared.data, close]);
  const near = useMemo(() => new Map(strange ? strange.near : mode === 'density' ? cellsOf(fire.near, measure) : []), [strange, mode, fire.near, measure]);
  const offer = useRef<((ring: [number, number][]) => void) | null>(null), before = useRef<string | null>(null);
  const held = useRef({ fire, points, near }); held.current = { fire, points, near };
  const busy = open > 0 || top.loading || compared.loading || sample.loading;

  useEffect(() => {
    let map: Engine;
    try {
      map = new maplibregl.Map({ container: box.current!, style: STYLE, minZoom: .4, maxZoom: 19, pixelRatio: Math.min(window.devicePixelRatio || 1, 3), canvasContextAttributes: { antialias: true }, attributionControl: false,
        ...(small && frame ? { bounds: [[frame[0], frame[1]], [frame[2], frame[3]]] as [[number, number], [number, number]], fitBoundsOptions: { padding: 18 }, cooperativeGestures: true }
          : { center: (frame ? [(frame[0] + frame[2]) / 2, Math.max(-40, Math.min(40, (frame[1] + frame[3]) / 2))] : [60, 15]) as [number, number], zoom: box.current!.clientWidth < 600 ? .9 : 1.9 }) });
    } catch { setProblem('This browser cannot draw the map, because WebGL is switched off.'); return; }
    engine.current = map;
    map.addControl({ onAdd: () => corner, onRemove: () => corner.remove() }, 'bottom-right');
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right');
    map.addControl(new maplibregl.ScaleControl({ unit: 'metric' }), 'bottom-right');
    map.on('load', () => {
      // Far away the map is a globe. It flattens while the reader zooms in, and is a flat map from zoom 4.6 on.
      map.setProjection({ type: ['interpolate', ['linear'], ['zoom'], 3.4, 'vertical-perspective', 4.6, 'mercator'] as any });
      map.setSky({ 'atmosphere-blend': ['interpolate', ['linear'], ['zoom'], 0, .9, 4, .5, 5, 0] as any });
      setReady(true);
      map.once('idle', () => setDrawn(true));
      void countryMap().then(land => { if (engine.current === map) (map.getSource('land') as GeoJSONSource).setData(land as Features); }).catch(() => undefined);
    });
    map.on('zoom', () => { setCloseUp(map.getZoom() >= SHARP_FROM); setHeight(Math.floor(map.getZoom())); latest.current.onZoom?.(map.getZoom()); setClose(map.getZoom() >= (latest.current.mode === 'points' ? SPOTS_FROM : NEAR_FROM)); });
    map.on('error', event => {
      const source = (event as { sourceId?: string }).sourceId ?? '';
      if (source === 'maptiler' && sharpFailed(map, (event.error as { status?: number } | undefined)?.status)) setSharp(false);
      if (source === 'streets' && map.getZoom() > 5) setProblem('The street map does not answer right now. The fire is not affected.');
      if (source === 'marble') withoutMarble(map);
      if (source === 'sentinel') setProblem('Some pictures from space cannot load right now.');
    });
    map.on('sourcedata', event => { if (event.sourceId === 'maptiler' && event.tile) sharpArrived(); });
    map.on('click', event => answer(map, event.point, event.lngLat.wrap().lng, event.lngLat.lat));
    const answer = (map: Engine, at: maplibregl.Point, lng: number, lat: number) => {
      const now = latest.current, { fire, points } = held.current;
      if (now.drawing && now.drawing !== 'none') {
        const first = corners.current[0];
        if (now.drawing === 'polygon' && corners.current.length >= 3 && map.project(first).dist(at) < 16) return finish(corners.current);
        corners.current = [...corners.current, [lng, lat]];
        return now.drawing === 'rectangle' && corners.current.length === 2 ? finish(corners.current) : showDraft();
      }
      const zoom = map.getZoom(), sees = now.mode === 'points' || (now.mode === 'density' && zoom > 6.3);
      // The hot spot under the finger, or else the honeycomb cell. Both are found in the numbers and not in the picture.
      const reach = 12 * 360 / (512 * 2 ** zoom);
      let spot: Point | undefined, near = 11;
      if (sees) for (const point of points) if (Math.abs(point.latitude - lat) < reach && Math.abs(point.longitude - lng) < reach) { const far = map.project([point.longitude, point.latitude]).dist(at); if (far < near) { near = far; spot = point; } }
      const cell = !spot && zoom > 4.7 && zoom < 9 && now.mode !== 'points' ? held.current.near.get(cellAt(lng, lat)) ?? null : null;
      const says: string[] = [], scale = now.measure === 'harmonized' ? 'on the common scale' : `as ${now.measure.toUpperCase()} reported them`;
      let head = `${degrees(lat, 'N', 'S')}, ${degrees(lng, 'E', 'W')}`;
      if (spot) {
        head = `${spot.sensor} · ${spot.satellite}`;
        says.push(spot.acq_datetime.replace('T', ' ').replace(/:\d\dZ$/, ' UTC'), `${spot.frp_mw == null ? 'Fire power not given' : `Fire power ${number(spot.frp_mw, 1)} MW`} · confidence ${({ l: 'low', n: 'normal', h: 'high' } as Record<string, string>)[spot.confidence] ?? spot.confidence}`, `Counts as ${number(spot.modis_equivalent, 2)} on the common scale`);
      } else if (now.mode !== 'points') {
        const amount = cell != null ? cell : zoom <= 4.7 && now.mode === 'density' ? around(fire.far, now.measure, lng, lat, zoom < 3 ? 2 : 1) : null;
        const where = cell != null ? 'in this honeycomb cell' : 'around here';
        if (amount == null) says.push(now.mode === 'density' ? 'No fire was seen here' : zoom > 4.7 ? 'Nothing unusual here' : 'Zoom in to see how unusual a place was');
        else if (now.mode === 'density') { head = `${number(amount)} detections`; says.push(`${where}, ${scale}`); if (zoom < 6.3) says.push('Zoom in to see the single hot spots'); }
        else { head = `${number(Math.abs(amount))} ${amount < 0 ? 'fewer' : 'more'} than usual`; says.push(where); }
      }
      const card = document.createElement('div'); card.className = 'map-card';
      const strong = document.createElement('strong'); strong.textContent = head; card.append(strong, ...says.map(text => { const line = document.createElement('span'); line.textContent = text; return line; }));
      if (now.onStudy) {
        const button = document.createElement('button'); button.textContent = 'Study this place';
        button.onclick = () => { const west = Math.floor(lng * 4) / 4, south = Math.floor(lat * 4) / 4; popup.current?.remove(); latest.current.onStudy?.([west, south, west + .25, south + .25]); };
        card.append(button);
      }
      const mine = now.area?.polygon ?? (now.area?.bbox && square(...now.area.bbox));
      if (mine && holds([mine], [lng, lat])) card.append(...choices());
      openCard([lng, lat], card);
    };
    /** What can be done with a drawn area: take it away, or open it in the calendar. */
    const choices = () => {
      const row = document.createElement('div'); row.className = 'map-choices';
      const add = (text: string, act: () => void) => { const button = document.createElement('button'); button.type = 'button'; button.textContent = text; button.onclick = () => { popup.current?.remove(); act(); }; row.append(button); };
      if (latest.current.onRemove) add('Remove', () => latest.current.onRemove?.());
      if (latest.current.onStudyArea) add('Study this area', () => latest.current.onStudyArea?.());
      return row.childElementCount ? [row] : [];
    };
    const openCard = (at: [number, number], card: HTMLElement) => {
      popup.current?.remove();
      const shown = new maplibregl.Popup({ maxWidth: '290px', offset: 8, closeOnClick: false }).setLngLat(at).setDOMContent(card).addTo(map);
      popup.current = shown;
      const quit = closeOutside(place => Boolean(shown.getElement()?.contains(place)), () => shown.remove(), place => !map.getContainer().contains(place)); shown.on('close', quit);
    };
    offer.current = ring => {
      const xs = ring.map(point => point[0]), ys = ring.map(point => point[1]), card = document.createElement('div'); card.className = 'map-card';
      const strong = document.createElement('strong'), says = document.createElement('span'); strong.textContent = 'Your area'; says.textContent = 'Every page now follows it. Click inside it to see these choices again.';
      card.append(strong, says, ...choices()); openCard([(Math.min(...xs) + Math.max(...xs)) / 2, Math.max(...ys)], card);
    };
    const showDraft = () => (map.getSource('draw') as GeoJSONSource).setData({ type: 'FeatureCollection', features: [
      ...corners.current.map(point => ({ type: 'Feature' as const, properties: {}, geometry: { type: 'Point' as const, coordinates: point } })), ...(corners.current.length > 1 ? lines([corners.current]).features : [])] });
    const finish = (ring: [number, number][]) => {
      const xs = ring.map(point => point[0]), ys = ring.map(point => point[1]), bbox: Bounds = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
      const shape: Shape = latest.current.drawing === 'polygon' ? { polygon: ring } : { bbox };
      corners.current = []; showDraft();
      if (bbox[0] < bbox[2] && bbox[1] < bbox[3]) latest.current.onDrawn?.(shape);
    };
    const observer = new ResizeObserver(() => map.resize()); observer.observe(box.current!);
    return () => { observer.disconnect(); map.remove(); engine.current = null; };
  }, []);

  // The pieces in sight, asked for again whenever the reader has moved. A new question starts anew, and the old picture stays until the new one stands.
  useEffect(() => {
    if (!ready) return;
    const map = engine.current!;
    if (mode === 'difference') { setOpen(0); return; }
    if (nothing) { setOpen(0); setFire(NONE); return; }
    let first = true, timer = 0, told = 0;
    const draw = () => { timer = 0; if (pieces.current !== mine) return; first = false; setFire(mine.fire()); };
    const mine = new Pieces(({ level, row, column }) => link(`/map/piece/${level}/${row}/${column}`, query), (left, wrong) => {
      if (pieces.current !== mine) return;
      setOpen(left); if (wrong) setTrouble(wrong); else if (!left && !wrong && told === 0) setTrouble('');
      told = wrong ? 1 : left ? told : 0;
      if (first && left && held.current.fire !== NONE) return;
      timer ||= window.setTimeout(draw, left ? 220 : 0);
    });
    pieces.current?.stop(); pieces.current = mine;
    const look = () => {
      const zoom = map.getZoom(), middle = map.getCenter().wrap(), { clientWidth: wide, clientHeight: high } = map.getContainer();
      const sight: Sight = { zoom, lng: middle.lng, lat: middle.lat, reach: reachOf(zoom, middle.lat, wide, high) };
      if (zoom >= 4.6) { const edges = map.getBounds(); sight.edges = [edges.getWest(), Math.max(-90, edges.getSouth()), edges.getEast(), Math.min(89.99, edges.getNorth())]; }
      mine.look(sight, mode === 'points' ? levelsAt(zoom).filter(level => level === 'spots') : undefined, inside);
    };
    let later = 0;
    const moved = () => { later ||= window.setTimeout(() => { later = 0; look(); }, 180); };
    map.on('move', moved); look();
    return () => { map.off('move', moved); clearTimeout(later); clearTimeout(timer); mine.stop(); if (pieces.current === mine) pieces.current = null; };
  }, [ready, query, mode, nothing, inside?.join()]);
  useEffect(() => { latest.current.onBusy?.(busy); if (busy) { waiting(1); return () => waiting(-1); } }, [busy]);
  useEffect(() => { latest.current.onSeen?.(mode === 'points' && !close ? { shown: points.length, shownOf: sample.data?.shown_of ?? 0, inView: false, about: sample.data?.exact === false } : { shown: points.length, shownOf: fire.shownOf, inView: true }); }, [points, sample.data, fire.shownOf, mode, close]);

  const brightest = useMemo<Top>(() => { const found = strange?.top ?? top.data?.[measure], part = strange ? 1 : bright?.part ?? 1; return { far: Math.max(1, (found?.far ?? 0) * part), near: Math.max(1, (found?.near ?? 0) * part) }; }, [strange, top.data, measure, bright?.part]);
  useEffect(() => {
    if (!ready) return;
    const map = engine.current!, color = fireColor(ramp);
    const far = strange ? strange.far : mode === 'density' ? fire.far : [];
    (map.getSource('soft') as GeoJSONSource).setData(soft(far, strange ? 'harmonized' : measure, brightest.far));
    (map.getSource('cells') as GeoJSONSource).setData(honeycomb(near, brightest.near, strange ? unusualColor : (_, part) => color(part)));
    map.setPaintProperty('soft-more', 'heatmap-color', softRamp(part => strange ? unusualColor(1, part) : color(part)));
    map.setPaintProperty('soft-less', 'heatmap-color', softRamp(part => unusualColor(-1, part)));
  }, [ready, mode, fire.far, near, strange, brightest, ramp, measure]);
  useEffect(() => {
    if (!ready) return;
    const map = engine.current!, opens = mode === 'density';
    map.setPaintProperty('cells', 'fill-opacity', fade(opens ? [[4.7, 0], [5.5, .9], [6.2, .85], [7.4, .2], [9, .05]] : [[4.7, 0], [5.5, .9], [6.5, .85], [8, .4], [10, .2]]));
    map.setPaintProperty('points', 'circle-opacity', mode === 'points' ? .82 : ['interpolate', ['linear'], ['zoom'], 6.1, 0, 7.1, .85]);
    map.setPaintProperty('points', 'circle-stroke-opacity', mode === 'points' ? 1 : ['interpolate', ['linear'], ['zoom'], 6.3, 0, 7.3, 1]);
    map.setLayoutProperty('points', 'visibility', mode === 'difference' ? 'none' : 'visible');
    setClose(map.getZoom() >= (mode === 'points' ? SPOTS_FROM : NEAR_FROM));
  }, [ready, mode]);
  useEffect(() => { if (ready) (engine.current!.getSource('points') as GeoJSONSource).setData(spots(points)); }, [ready, points]);
  useEffect(() => { if (ready) (engine.current!.getSource('steady') as GeoJSONSource).setData(lines((steady ?? []).map(cell => square(cell.west, cell.south, cell.west + .25, cell.south + .25)))); }, [ready, steady]);
  useEffect(() => { popup.current?.remove(); }, [mode, query]);
  useEffect(() => {
    if (!ready) return;
    setProblem(''); setSharp(false);
    let wanted = true;
    void showView(engine.current!, view, skyKey, () => wanted).then(good => { if (wanted) setSharp(good); });
    return () => { wanted = false; };
  }, [ready, view, skyKey]);
  useEffect(() => {
    if (!ready) return;
    const ring = area?.polygon ? [...area.polygon, area.polygon[0]] : area?.bbox ? square(...area.bbox) : null;
    (engine.current!.getSource('area') as GeoJSONSource).setData(ring ? { type: 'FeatureCollection', features: [{ type: 'Feature', properties: {}, geometry: { type: 'Polygon', coordinates: [ring] } }] } : EMPTY);
    // A new area asks at once what the reader wants to do with it. One that was there before the map opened does not.
    const now = JSON.stringify(ring); if (before.current !== null && ring && before.current !== now && latest.current.onStudyArea) offer.current?.(ring); before.current = now;
  }, [ready, JSON.stringify([area?.bbox, area?.polygon])]);
  useEffect(() => {
    if (!ready) return;
    let wanted = true;
    const show = (rings: [number, number][][]) => { if (wanted) (engine.current!.getSource('chosen') as GeoJSONSource).setData(lines(rings)); };
    if (chosen || !country) show(chosen ?? []);
    else void countryMap().then(map => show(map.features.find(item => item.properties.code === country)?.geometry.coordinates.map(polygon => polygon[0]) ?? [])).catch(() => undefined);
    return () => { wanted = false; };
  }, [ready, chosen, country]);
  useEffect(() => {
    if (!ready || !frame || (!resets && !small)) return;
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    engine.current!.fitBounds([[frame[0], Math.max(-80, frame[1])], [frame[2], Math.min(82, frame[3])]], { padding: 34, maxZoom: 9, duration: still || small ? 0 : 2600 });
  }, [ready, frame?.join(), resets]);
  useEffect(() => {
    if (!ready) return;
    corners.current = [];
    (engine.current!.getSource('draw') as GeoJSONSource).setData(EMPTY);
    engine.current!.getCanvas().style.cursor = drawing === 'none' ? '' : 'crosshair';
    if (drawing !== 'none') popup.current?.remove();
  }, [ready, drawing]);

  const wrong = trouble || top.error || compared.error || sample.error;
  return <div className="map-box"><div ref={box} className="map" role="application" aria-label={label} />
    {sharp && closeUp && <div className="map-maptiler"><a href="https://www.maptiler.com" target="_blank" rel="noreferrer"><img src="https://api.maptiler.com/resources/logo.svg" alt="MapTiler" height={20} /></a>
      <span><a href="https://www.maptiler.com/copyright/" target="_blank" rel="noreferrer">© MapTiler</a> <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap contributors</a></span></div>}
    {createPortal(<MapSource sources={sourcesOf(view, height, sharp && closeUp)} credit={height >= 3 && !(sharp && closeUp)} />, corner)}
    {(problem || wrong || busy || !drawn) && <div className="map-note" role="status">{problem || wrong || (drawn ? 'Loading…' : 'Loading the map…')}</div>}
  </div>;
}
