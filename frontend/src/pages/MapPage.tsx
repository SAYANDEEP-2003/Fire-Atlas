import { useEffect, useRef, useState } from 'react';
import { areaQuery, link, useApi, type Bounds, type Measure, type Series, type Steady } from '../api';
import { RAMPS, type RampName } from '../colors';
import { Choice, Icon } from '../components/ui';
import { MONTHS, SHORT_MONTHS, day, number, parseBounds } from '../format';
import FireMap, { type Drawing, type MapMode, type Seen } from '../map/FireMap';
import MapLegend from '../map/MapLegend';
import MapSwitch, { ViewChoice } from '../map/MapSwitch';
import { useOutside } from '../outside';
import type { MapView } from '../map/basemap';
import type { PageProps } from './types';

/** The months of a year as buttons, with one that plays them. In the density map, "All" is the chosen period. */
function Timeline({ years, year, month, playing, whole, onYear, onMonth, onPlay }: {
  years: number[]; year: number; month: number | null; playing: boolean; whole: boolean;
  onYear: (year: number) => void; onMonth: (month: number | null) => void; onPlay: () => void;
}) {
  return <div className="timeline" role="group" aria-label="Month on the map">
    <button className="timeline-play" onClick={onPlay} title={playing ? 'Pause' : 'Play the year'}><Icon name={playing ? 'pause' : 'play'} size={17} /><span className="sr-only">{playing ? 'Pause' : 'Play the year'}</span></button>
    <select aria-label="Year on the map" value={year} onChange={event => onYear(Number(event.target.value))}>{years.map(item => <option key={item}>{item}</option>)}</select>
    <div className="timeline-months">
      {whole && <button aria-pressed={month == null} onClick={() => onMonth(null)}>All</button>}
      {SHORT_MONTHS.map((name, i) => <button key={name} aria-pressed={month === i + 1} aria-label={`${MONTHS[i]} ${year}`} onClick={() => onMonth(i + 1)}>{name}</button>)}
    </div>
  </div>;
}

const remembered = () => { try { return localStorage.getItem('ramp'); } catch { return null; } };

export default function MapPage({ selection, setSelection, regions, status, version, outline, frame }: PageProps) {
  const [mode, setMode] = useState<MapMode>('density');
  const [measure, setMeasure] = useState<Measure>('harmonized');
  const [ramp, setRamp] = useState<RampName>(() => { const kept = remembered(); return kept && kept in RAMPS ? kept as RampName : 'ember'; });
  const [drawing, setDrawing] = useState<Drawing>('none');
  const [zoom, setZoom] = useState(0);
  const [view, setView] = useState<MapView>('normal');
  const [showSteady, setShowSteady] = useState(false);
  // The map opens on the fire of the whole world. The chosen place is outlined, and its fire can be shown alone.
  const [everywhere, setEverywhere] = useState(status.whole_world);
  const [seen, setSeen] = useState<Seen>({ shown: 0, shownOf: 0, inView: true }), [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false), panel = useOutside<HTMLElement>(open, () => setOpen(false));
  const [resets, setResets] = useState(0);
  const [typed, setTyped] = useState('');
  const [mistake, setMistake] = useState('');
  const [lastYear, lastMonth] = [Number(selection.end.slice(0, 4)), Number(selection.end.slice(5, 7))];
  const [year, setYear] = useState(lastYear);
  const [month, setMonth] = useState<number | null>(null);
  const [playing, setPlaying] = useState(false);
  const stage = useRef<HTMLDivElement>(null);
  const shownMonth = month ?? lastMonth;

  const place = areaQuery(selection, false), world = everywhere && mode !== 'difference' || !place;
  const byMonth = mode === 'density' && month != null, monthText = `${year}-${String(shownMonth).padStart(2, '0')}`;
  const dates = byMonth ? `start=${monthText}-01&end=${monthText}-${new Date(Date.UTC(year, shownMonth, 0)).getUTCDate()}` : `start=${selection.start}&end=${selection.end}`;
  const query = world ? dates : `${place}&${dates}`;
  const counts = useApi<Series>(mode === 'density' ? link('/series', `${query}&period=year`) : null, version).data?.series;
  const total = counts?.length ? counts.reduce((sum, row) => sum + (row[measure] ?? 0), 0) : null;
  const steady = useApi<Steady>(showSteady ? link('/map/steady', place) : null, version);

  useEffect(() => {
    if (!playing || busy) return;
    const timer = setTimeout(() => {
      const next = shownMonth % 12 + 1;
      if (year === lastYear && next > lastMonth) setMonth(1); else setMonth(next);
    }, mode === 'difference' ? 1500 : 850);
    return () => clearTimeout(timer);
  }, [playing, busy, shownMonth, mode, year, lastYear, lastMonth]);
  const play = () => { if (!playing && month == null) setMonth(1); setPlaying(!playing); };
  const pick = (next: MapMode) => { setMode(next); setPlaying(false); if (next === 'difference') setMeasure('harmonized'); };

  const firstYear = Math.min(...regions.filter(item => !selection.region || item.code === selection.region).flatMap(item => Object.values(item.sensors).map(days => Number(days!.first.slice(0, 4)))));
  const years = Array.from({ length: lastYear - firstYear + 1 }, (_, i) => lastYear - i);
  const useBox = (bbox: Bounds) => setSelection({ ...selection, region: null, bbox, polygon: undefined });
  const when = mode === 'difference' || byMonth ? `${MONTHS[shownMonth - 1]} ${year}` : `${day(selection.start)} to ${day(selection.end)}`;

  return <div className="map-stage" ref={stage}>
    <FireMap mode={mode} measure={measure} ramp={ramp} query={query} inside={world ? null : frame} unusual={`${place}&year=${year}&month=${shownMonth}`} onZoom={setZoom} onSeen={setSeen} onBusy={setBusy}
      bright={byMonth ? { query: `${world ? '' : `${place}&`}start=${year}-01-01&end=${year}-12-31`, part: .25 } : undefined} steady={showSteady ? steady.data?.cells : undefined} resets={resets} skyKey={status.maptiler_key}
      frame={frame} area={selection} chosen={outline} country={selection.region} drawing={drawing} view={view} label={`Fire map, ${when}`}
      onStudy={useBox}
      onDrawn={shape => { setDrawing('none'); 'bbox' in shape ? useBox(shape.bbox) : setSelection({ ...selection, region: null, bbox: undefined, polygon: shape.polygon }); }} />
    <div className="map-top">
      <p className="map-title"><b>{when}</b>{mode === 'density' && total != null && <span>{number(total)} {measure === 'harmonized' ? 'on one scale' : `${measure.toUpperCase()} detections`}{world ? ' in the world' : ''}</span>}</p>
      <Choice label="What to show" value={mode} onChange={pick} options={[
        { value: 'density', label: 'Density' }, { value: 'difference', label: 'Against usual' }, { value: 'points', label: 'Hot spots' }]} />
      {mode !== 'difference' && <MapSwitch measure={measure} onMeasure={setMeasure} points={mode === 'points'} />}
    </div>
    <div className="map-tools" role="group" aria-label="Map tools">
      <button aria-pressed={drawing === 'rectangle'} onClick={() => setDrawing(drawing === 'rectangle' ? 'none' : 'rectangle')}><Icon name="rectangle" size={16} />Rectangle</button>
      <button aria-pressed={drawing === 'polygon'} onClick={() => setDrawing(drawing === 'polygon' ? 'none' : 'polygon')}><Icon name="polygon" size={16} />Shape</button>
      <button onClick={() => setResets(resets + 1)}><Icon name="home" size={16} />Fly to area</button>
      {document.fullscreenEnabled && <button onClick={() => { if (document.fullscreenElement) void document.exitFullscreen(); else void stage.current?.requestFullscreen?.(); }}><Icon name="full" size={16} />Full screen</button>}
      <button aria-expanded={open} aria-controls="map-layers" onClick={() => setOpen(!open)}><Icon name="layers" size={16} />Layers</button>
    </div>
    {open && <aside className="map-side" id="map-layers" aria-label="Layers" ref={panel}>
      <ViewChoice view={view} onView={setView} />
      {mode === 'density' && <fieldset><legend>Colours</legend><div className="ramps">{(Object.keys(RAMPS) as RampName[]).map(name =>
        <label key={name}><input type="radio" name="ramp" checked={ramp === name} onChange={() => { setRamp(name); try { localStorage.setItem('ramp', name); } catch { /* this browser keeps nothing, so the colours start again next time */ } }} /><i style={{ background: `linear-gradient(90deg, ${RAMPS[name].stops.join(',')})` }} /><span>{RAMPS[name].label}<small>{RAMPS[name].note}</small></span></label>)}</div></fieldset>}
      <fieldset><legend>On the map</legend>
        {status.whole_world && mode !== 'difference' && Boolean(selection.region || selection.bbox || selection.polygon) && <label className="tick"><input type="checkbox" checked={!everywhere} onChange={event => setEverywhere(!event.target.checked)} />Only the fire of the chosen place</label>}
        <label className="tick"><input type="checkbox" checked={showSteady} onChange={event => setShowSteady(event.target.checked)} />Outline places that burn all year</label>
        {showSteady && steady.data && <p>{steady.data.cells.length ? `${number(steady.data.cells.length)} cells burn in at least ten months of most years, with ${number(100 * (steady.data.share ?? 0), 1)}% of the fire. They are often factories, gas flares or volcanoes.`
          : steady.data.years.length ? 'No place here burns in nearly every month.' : 'This needs at least three complete years.'}</p>}</fieldset>
      <form className="typed" onSubmit={event => { event.preventDefault(); const box = parseBounds(typed); if (typeof box === 'string') setMistake(box); else { setMistake(''); useBox(box); } }}>
        <label htmlFor="edges">Type a place or the edges of an area</label>
        <div><input id="edges" value={typed} placeholder="20.3, 85.8" aria-describedby="edges-note" onChange={event => setTyped(event.target.value)} /><button className="button small">Go</button></div>
        <small id="edges-note" className={mistake ? 'is-error' : ''}>{mistake || 'Latitude, longitude. Or west, south, east, north'}</small>
      </form>
    </aside>}
    <div className="map-bottom">
      <MapLegend mode={mode} measure={measure} ramp={ramp} seen={seen} zoom={zoom} />
    </div>
    {mode !== 'points' && <Timeline years={years} year={year} month={mode === 'difference' ? shownMonth : month} playing={playing} whole={mode === 'density'}
      onYear={next => { setYear(next); if (month == null && mode === 'density') setMonth(1); }} onMonth={next => { setMonth(next); setPlaying(false); }} onPlay={play} />}
    {drawing === 'none' && zoom < 2.6 && <div className="map-hint is-zoom">Zoom in to reach the single hot spots</div>}
    {drawing !== 'none' && <div className="map-hint">{drawing === 'rectangle' ? 'Click two opposite corners' : 'Click the corners, then click the first one again to finish'}<button onClick={() => setDrawing('none')}>Cancel</button></div>}
  </div>;
}
