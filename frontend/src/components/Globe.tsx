import { useEffect, useMemo, useState } from 'react';
import { link, type Bounds } from '../api';
import { RAMPS, rampColor, share } from '../colors';
import { countryMap, file } from '../loading';
import { Pieces, type FarRow } from '../map/pieces';

type Outline = [number, number][];
const SIZE = 640, RADIUS = 300, MIDDLE = SIZE / 2, RAD = Math.PI / 180;
const BANDS = 6;

/** The Earth as seen from far away, straight above one point. Returns x, y and whether the point faces us. */
export function globeView(lon0: number, lat0: number) {
  const [sin0, cos0] = [Math.sin(lat0 * RAD), Math.cos(lat0 * RAD)];
  return (lon: number, lat: number): [number, number, boolean] => {
    const l = (lon - lon0) * RAD, sin = Math.sin(lat * RAD), cos = Math.cos(lat * RAD);
    const x = cos * Math.sin(l), y = cos0 * sin - sin0 * cos * Math.cos(l), depth = sin0 * sin + cos0 * cos * Math.cos(l);
    return [MIDDLE + RADIUS * x, MIDDLE - RADIUS * y, depth > 0];
  };
}
type View = ReturnType<typeof globeView>;

/** A closed outline. Points behind the horizon are moved onto it, and details below a pixel are left out. */
function land(ring: Outline, view: View): string {
  let path = '', facing = false, lastX = NaN, lastY = NaN;
  for (const [lon, lat] of ring) {
    let [x, y, front] = view(lon, lat);
    if (front) facing = true;
    else {
      const [dx, dy] = [x - MIDDLE, y - MIDDLE], length = Math.hypot(dx, dy) || 1;
      [x, y] = [MIDDLE + dx / length * RADIUS, MIDDLE + dy / length * RADIUS];
    }
    if (Math.abs(x - lastX) + Math.abs(y - lastY) < .5) continue;
    path += `${path ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`;
    [lastX, lastY] = [x, y];
  }
  return facing && path.includes('L') ? `${path}Z` : '';
}
function line(points: Outline, view: View): string {
  let path = '', drawing = false;
  for (const [lon, lat] of points) {
    const [x, y, front] = view(lon, lat);
    if (front) path += `${drawing ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`;
    drawing = front;
  }
  return path;
}
const steps = (from: number, to: number, by: number) => Array.from({ length: Math.round((to - from) / by) + 1 }, (_, i) => from + i * by);
const degrees = (value: number, plus: string, minus: string) => value === 0 ? '0°' : `${Math.abs(value)}°${value > 0 ? plus : minus}`;

/** The opening picture: this record's own fires on a globe turned towards the chosen place. Drawn here, not a photo. */
export default function Globe({ query, frame, label }: { query: string; frame: Bounds | null; label: string }) {
  const [rings, setRings] = useState<Outline[]>([]);
  useEffect(() => {
    let wanted = true;
    countryMap().then(map => {
      if (wanted) setRings(map.features.flatMap(country => country.geometry.coordinates.map(polygon => polygon[0])));
    }).catch(() => undefined);  // the globe is decoration, so the page works without it
    // The fine outlines take the place of the simple ones a moment later.
    const timer = setTimeout(() => file<{ land: number[][] }>('/globe.json', true).then(fine => { if (wanted) setRings(fine.land.map(steps => { const ring: Outline = []; let x = 0, y = 0; for (let i = 0; i < steps.length; i += 2) { x += steps[i]; y += steps[i + 1]; ring.push([x / 100, y / 100]); } return ring; })); }).catch(() => undefined), 900);
    return () => { wanted = false; clearTimeout(timer); };
  }, []);
  const [lon0, lat0] = frame ? [Math.round((frame[0] + frame[2]) / 2), Math.max(-55, Math.min(55, Math.round((frame[1] + frame[3]) / 2)))] : [20, 10];
  // Only the pieces on this side of the globe are asked for, and of those only the ones that the place touches.
  const [cells, setCells] = useState<FarRow[]>([]);
  useEffect(() => {
    const pieces = new Pieces(({ level, row, column }) => link(`/map/piece/${level}/${row}/${column}`, query), left => { if (!left) setCells(pieces.fire().far); });
    pieces.look({ zoom: 0, lng: lon0, lat: lat0, reach: 85 }, ['far'], frame);
    return () => pieces.stop();
  }, [query, lon0, lat0]);
  const view = useMemo(() => globeView(lon0, lat0), [lon0, lat0]);
  const countries = useMemo(() => rings.map(ring => land(ring, view)).join(''), [rings, view]);
  const graticule = useMemo(() => [
    ...steps(-180, 165, 15).map(lon => line(steps(-80, 80, 4).map(lat => [lon, lat]), view)),
    ...steps(-75, 75, 15).map(lat => line(steps(-180, 180, 4).map(lon => [lon, lat]), view)),
  ].join(''), [view]);
  const names = useMemo(() => {
    const [column, row] = [Math.round(lon0 / 15) * 15 - 30, Math.round(lat0 / 15) * 15 - 30];
    return [
      ...steps(-60, 60, 15).map(lat => ({ text: degrees(lat, 'N', 'S'), at: view(column, lat) })),
      ...steps(-60, 60, 15).map(step => ({ text: degrees(((lon0 - lon0 % 15 + step + 540) % 360) - 180, 'E', 'W'), at: view(lon0 - lon0 % 15 + step, row) })),
    ].filter((name, i, all) => name.at[2] && Math.hypot(name.at[0] - MIDDLE, name.at[1] - MIDDLE) < RADIUS * .9
      && !all.slice(0, i).some(other => Math.hypot(name.at[0] - other.at[0], name.at[1] - other.at[1]) < 24));
  }, [view, lon0, lat0]);
  const fires = useMemo(() => {
    const top = cells.reduce((most, cell) => Math.max(most, cell[4]), 1);
    const bands = Array.from({ length: BANDS }, () => '');
    for (const cell of cells) {
      if (cell[4] <= 0) continue;
      const [x, y, front] = view(cell[0], cell[1]);
      if (front) bands[Math.min(BANDS - 1, Math.floor(share(cell[4], top) * BANDS))] += `M${x.toFixed(1)} ${y.toFixed(1)}h.01`;
    }
    return bands;
  }, [cells, view]);

  return <svg className="globe" viewBox={`0 0 ${SIZE} ${SIZE}`} role="img" aria-label={label}>
    <defs>
      <filter id="globe-soft" x="0" y="0" width={SIZE} height={SIZE} filterUnits="userSpaceOnUse"><feGaussianBlur stdDeviation="3.4" /></filter>
      <radialGradient id="globe-sea" cx="38%" cy="32%" r="75%"><stop offset="0" stopColor="#16283a" /><stop offset=".62" stopColor="#0d1925" /><stop offset="1" stopColor="#080f18" /></radialGradient>
      <radialGradient id="globe-air" cx="50%" cy="50%" r="50%"><stop offset=".94" stopColor="#5f93b5" stopOpacity=".3" /><stop offset="1" stopColor="#5f93b5" stopOpacity="0" /></radialGradient>
    </defs>
    <circle cx={MIDDLE} cy={MIDDLE} r={RADIUS + 14} fill="url(#globe-air)" />
    <circle cx={MIDDLE} cy={MIDDLE} r={RADIUS} fill="url(#globe-sea)" />
    <path d={countries} fill="#22384b" stroke="#0b1621" strokeWidth=".7" />
    <path d={graticule} fill="none" stroke="#6f9ab6" strokeOpacity=".22" strokeWidth=".7" />
    {names.map(({ text, at }) => <text key={text + at[0]} x={at[0] + 4} y={at[1] - 4} fill="#8fb2c8" fillOpacity=".75" fontSize="9.5">{text}</text>)}
    <g className="globe-fires" fill="none" strokeLinecap="round">
      {/* Soft areas instead of single squares: each step of strength is one blurred layer. */}
      {fires.map((path, i) => path && <path key={i} d={path} filter="url(#globe-soft)" stroke={rampColor(RAMPS.ember.stops, .16 + .84 * (i + .5) / BANDS)} strokeOpacity={.42 + i * .1} strokeWidth={9 - i * .7} />)}
    </g>
    <circle cx={MIDDLE} cy={MIDDLE} r={RADIUS} fill="none" stroke="#8fb8d2" strokeOpacity=".5" strokeWidth="1" />
  </svg>;
}
