/** Turns the pieces of the map into what MapLibre draws: soft colour, honeycomb cells and single hot spots. */
import { cellToBoundary, latLngToCell } from 'h3-js';
import type { DifferenceCell, Measure, Point } from '../api';
import { DIVERGING, RAMPS, SERIES, rampColor, share, type RampName } from '../colors.ts';
import type { FarRow, NearRow, SpotRow } from './pieces';

export type Features = GeoJSON.FeatureCollection;
export const EMPTY: Features = { type: 'FeatureCollection', features: [] };
export interface Top { far: number; near: number }
export const SATELLITES = ['Terra', 'Aqua', 'Suomi NPP', 'NOAA-20'];
const HONEYCOMB = 4;
/** How far the soft colour of one half-degree square reaches, in degrees, and the same in pixels at zoom 0. */
const SPREAD = .95;
export const REACH = SPREAD * 512 / 360;
/** What a square adds to the soft layer: a wide area in which every square has half of the top value gets the brightest colour. */
const PER_SQUARE = 2 / (.3989 * Math.PI / 4.5 * (SPREAD / .5) ** 2);
const AT: Record<Measure, 2 | 3 | 4> = { modis: 2, viirs: 3, harmonized: 4 };

/** The colours of the soft layer: clear, then along the ramp. */
export const softRamp = (color: (part: number) => string) => ['interpolate', ['linear'], ['heatmap-density'], 0, 'rgba(0,0,0,0)', ...[.015, .04, .09, .16, .25, .36, .5, .64, .8, 1].flatMap(at => {
  const part = Math.sqrt(at); return [at, color(part).replace('rgb(', 'rgba(').replace(')', `,${(.95 * Math.min(1, (part - .08) / .42)).toFixed(3)})`)]; })] as any;
export const fireColor = (ramp: RampName) => (part: number) => rampColor(RAMPS[ramp].stops, .1 + .9 * part);
export const unusualColor = (amount: number, part: number) => rampColor(DIVERGING, .5 + Math.sign(amount) * part / 2);

const spot = (lng: number, lat: number, properties: Record<string, unknown>): GeoJSON.Feature => ({ type: 'Feature', properties, geometry: { type: 'Point', coordinates: [lng, lat] } });
export const soft = (rows: FarRow[], measure: Measure, top: number): Features => ({ type: 'FeatureCollection', features: top <= 0 ? [] : rows.filter(row => row[AT[measure]]).map(row =>
  spot(row[0], row[1], { kind: row[AT[measure]] < 0 ? 'less' : 'more', weight: Math.abs(row[AT[measure]]) / top * PER_SQUARE })) });

/** The honeycomb cell that holds a place. */
export const cellAt = (lng: number, lat: number) => latLngToCell(lat, lng, HONEYCOMB);
const outlines = new Map<string, [number, number][]>();
/** The six corners of a honeycomb cell. A cell on the 180 degree line stays in one piece. */
export function hexagon(id: string): [number, number][] {
  let ring = outlines.get(id);
  if (!ring) {
    ring = cellToBoundary(id, true) as [number, number][];
    if (Math.max(...ring.map(point => point[0])) - Math.min(...ring.map(point => point[0])) > 180) ring = ring.map(([lng, lat]) => [lng < 0 ? lng + 360 : lng, lat]);
    outlines.set(id, ring);
  }
  return ring;
}
export const honeycomb = (cells: Iterable<[string, number]>, top: number, color: (amount: number, part: number) => string): Features => ({ type: 'FeatureCollection', features: top <= 0 ? [] : [...cells].filter(([, amount]) => Math.abs(amount) > .3).map(([id, amount]) => {
  const part = Math.min(1, share(Math.abs(amount), top));
  return { type: 'Feature', properties: { id, amount, color: color(amount, part), strength: .22 + .74 * part }, geometry: { type: 'Polygon', coordinates: [hexagon(id)] } };
}) });
export const cellsOf = (rows: NearRow[], measure: Measure) => rows.map(row => [row[0], row[AT[measure] - 1] as number] as [string, number]);

/** Single hot spots: their colour says which sensor saw them, and their size how much heat they gave off. */
export const spots = (points: Point[]): Features => ({ type: 'FeatureCollection', features: points.map(point => spot(point.longitude, point.latitude, { color: SERIES[point.sensor === 'MODIS' ? 'modis' : 'viirs'], size: Math.min(3, Math.log10(1 + (point.frp_mw ?? 0))) })) });
const CONFIDENCE: Record<number, string> = { 101: 'nominal', 102: 'high' };      // MODIS gives a number up to 100 instead
export const pointOf = ([longitude, latitude, satellite, frp_mw, day, minute, confidence, night, modis_equivalent]: SpotRow): Point => ({
  longitude, latitude, satellite: SATELLITES[satellite], sensor: satellite < 2 ? 'MODIS' : 'VIIRS', frp_mw, acq_datetime: new Date((day * 1440 + minute) * 60000).toISOString().slice(0, 19) + 'Z',
  confidence: CONFIDENCE[confidence] ?? `${confidence}%`, daynight: night ? 'N' : 'D', quality: '', modis_equivalent });

/** The value that the brightest colour stands for: high, but not set by one extreme place. */
export function topValue(values: number[]): number {
  if (!values.length) return 0;
  const sorted = [...values].sort((a, b) => a - b);
  return Math.max(1, sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * .995))]);
}
/** The comparison with the usual comes in quarter-degree squares. They become half-degree points for far away and honeycomb cells for near. */
export function unusual(cells: DifferenceCell[], close: boolean): { far: FarRow[]; near: [string, number][]; top: Top } {
  const half = new Map<number, number>(), hexes = new Map<string, number>();
  for (const { west, south, difference } of cells) {
    const key = Math.floor((south + 90) * 2) * 720 + Math.floor((west + 180) * 2);
    half.set(key, (half.get(key) ?? 0) + difference);
    if (close) for (const a of [.0625, .1875]) for (const b of [.0625, .1875]) { const id = latLngToCell(south + a, west + b, HONEYCOMB); hexes.set(id, (hexes.get(id) ?? 0) + difference / 4); }
  }
  const far = [...half].map(([key, amount]) => [key % 720 / 2 - 179.75, Math.floor(key / 720) / 2 - 89.75, 0, 0, amount] as FarRow);
  return { far, near: [...hexes], top: { far: topValue(far.map(row => Math.abs(row[4]))), near: topValue([...hexes.values()].map(Math.abs)) } };
}
/** How much fire lies around a place, seen from far away. */
export const around = (rows: FarRow[], measure: Measure, lng: number, lat: number, degrees: number) => rows.reduce((sum, row) =>
  Math.abs(row[1] - lat) <= degrees && Math.abs(((row[0] - lng + 540) % 360) - 180) <= degrees / Math.max(.2, Math.cos(lat * Math.PI / 180)) ? sum + row[AT[measure]] : sum, 0);
