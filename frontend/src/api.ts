import { laterOf, mayPass, patient } from './patient';
import { SERVER } from './server';
import { useEffect, useState } from 'react';
import { waiting } from './loading';
import { makeMemory } from './memory';

export type Bounds = [west: number, south: number, east: number, north: number];
export type Measure = 'harmonized' | 'modis' | 'viirs';
export type Source = 'MODIS' | 'SNPP' | 'NOAA20';
export type Period = 'day' | 'month' | 'year';

export interface Selection {
  region: string | null;
  /** A state or province of the region, by its name. */
  state?: string;
  bbox?: Bounds;
  polygon?: [number, number][];
  /** The country in which a drawn area lies. The server does not need it. */
  home?: string;
  start: string;
  end: string;
}
export interface SensorDays { first: string; last: string; days: number; near_real_time_days: number }
export interface Region { code: string; name: string; synthetic: boolean; bbox: Bounds; sensors: Partial<Record<Source, SensorDays>> }
/** `launched` and `first_picture` belong to the satellite and its camera. `first` is the first day of its fire record. */
export interface SensorRecord { source: Source; sensor: 'MODIS' | 'VIIRS'; satellite: string; launched: string; first_picture: string | null; first: string; last: string | null; needs_key: boolean }
export interface Status {
  regions: Region[]; synthetic: boolean; today: string; records: SensorRecord[];
  /** The record covers every country, and not only those that were imported one by one. */
  whole_world: boolean;
  /** MapTiler's key for the sharp satellite pictures, when the server has one. Everyone who opens the page can see it, so it only works for this site. */
  maptiler_key?: string | null;
  /** The public website leaves the rest out, because nobody can import there. */
  public: boolean; key_configured?: boolean;
  import?: { running: boolean; message: string; progress: number; error: string | null };
}
export interface Bucket {
  period_start: string; modis: number | null; viirs: number | null; total: number; harmonized: number | null;
  frp_mean_mw: number | null; frp_sum_mw: number; frp_observation_count: number;
  covered_days: number; modis_days: number; viirs_days: number; complete: boolean;
}
export interface Series { period: Period; calibrated: boolean; series: Bucket[]; scale_error_percent?: number | null; covered_days: number; data_available: boolean }
export interface Spread { n: number; min: number; p25: number; median: number; p75: number; max: number }
export type Level = 'record_high' | 'well_above' | 'above' | 'normal' | 'below' | 'well_below' | 'record_low' | 'unknown';
export interface Comparison {
  available: boolean; measure: Measure; year: number; month: number; value: number; through_day: number; complete: boolean;
  history: { year: number; value: number }[]; baseline: Spread | null; level: Level; label: string;
  difference_percent: number | null; years_below: number | null;
  conversion_error_percent?: number | null; clear?: boolean | null;
  /** MODIS saw at least twice what one scale says, in a year in which one scale follows VIIRS. */
  later_fires?: { modis: number; times: number | null } | null;
  months: (Partial<Spread> & { month: number; n: number; current: number | null })[];
  running: { day: string; median: number | null; p25: number | null; p75: number | null; current: number | null }[];
}
export interface Scores { bias_percent: number; typical_error_percent: number; correlation: number | null; kge: number | null; n: number }
export interface Validation {
  years: number[]; monthly_error_p90: number | null;
  monthly: Record<'fire_atlas' | 'single_ratio' | 'no_conversion', Scores | null>;
  zone_monthly: Record<'fire_atlas' | 'single_ratio' | 'no_conversion', Scores | null>;
  months: { month: string; observed: number; fire_atlas: number; single_ratio: number }[];
}
export interface DayRecord {
  available: boolean; measure: Measure; first: string; last: string;
  values: (number | null)[]; usual: (number | null)[]; seen: string;
}
export interface Around { early: string; usual: string; late: string }
export interface Season {
  share: number; first: string; last: string; start: Around; peak: Around; end: Around; open_now: boolean;
  years: { year: number; start: string; peak: string; end: string; days: number; total: number }[];
}
export interface Seasons { available: boolean; years: number[]; seasons: Season[]; stored_until?: string; curve?: number[] }
export type AreaSize = 'country' | '2' | '1' | '0.5' | '0.25';
export interface SizeScore { fire_atlas_percent: number; single_ratio_percent: number; pixel_area_percent: number; chance_percent: number; compared: number }
export type SizeScores = Partial<Record<AreaSize, SizeScore | null>>;
export interface Scorecard { years: number[]; left_out: SizeScores; later_years: SizeScores & { made_from: number[]; tested_on: number[] } }
export interface SourceModel {
  calibrated: boolean; overlap_days: number; calibration_years: number[]; drift_years_used: boolean;
  viirs_per_modis: number | null; validation: Validation | null; scorecard?: Scorecard | null;
}
export interface Model {
  built_at: string; calibrated: boolean; sources: { snpp: SourceModel; noaa20: SourceModel };
  silent_days?: Record<string, number>; modis_used_until: string | null; drift_years_used: boolean; terra_only_scaled: boolean; terra_single_ratio?: number | null; terra_only_until: string;
}
export interface GridCell { west: number; south: number; harmonized: number; modis?: number; viirs?: number }
export interface MonthsCell { west: number; south: number; months: number[] }
export interface SteadyCell { west: number; south: number; per_year: number }
export interface Steady { years: number[]; cells: SteadyCell[]; share: number | null }
export interface DifferenceCell { west: number; south: number; value: number; median: number; difference: number }
export interface Point {
  acq_datetime: string; latitude: number; longitude: number; sensor: 'MODIS' | 'VIIRS'; satellite: string;
  confidence: string; frp_mw: number | null; daynight: 'D' | 'N'; quality: string; modis_equivalent: number;
}
/** One day in detail: where it burned, by state or country and by map square, and its strongest hot spot. */
export interface DayDetail {
  available: boolean; day: string; night_percent: number | null;
  places: { name: string; share: number }[];
  /** `place` is a position in the list above. */
  cells: { west: number; south: number; amount: number; place: number }[];
  /** Hot spots in each hour of the day in UTC. Empty when there were none. */
  hours: number[];
  strongest: { frp_mw: number; latitude: number; longitude: number; satellite: string; time_utc: string; daynight: 'D' | 'N'; place: string } | null;
}
export interface Shapes { states: { name: string; rings: [number, number][][] }[] }
export interface Weather {
  available: boolean; warmest_c: number; coolest_c: number | null; usual_warmest_c: number | null; rain_mm: number | null; rain_week_mm: number | null; humidity_percent: number | null; wind_kmh: number | null;
  source: string; source_url: string;
  /** Only when an hour was asked for. */
  hour?: { available: boolean; utc?: string; temperature_c?: number; humidity_percent?: number | null; rain_mm?: number | null; wind_kmh?: number | null; source?: string; source_url?: string };
}
/** `place` is the place that the stories name, and `why` says why there are none. */
export interface News { available: boolean; place?: string; items: { kind: string; title: string; outlet: string; day: string; url: string; translated_from?: string | null; summary?: string | null; from_address?: boolean }[]; why?: string; unfinished?: boolean; source?: string; source_url?: string }
export interface Summary { lines: string[]; imagery: { day: string; browse_url: string } }

const BASE = `${SERVER}/api/v1`;

export function areaQuery(selection: Selection, withDates = true): string {
  const query = new URLSearchParams();
  if (selection.region) query.set('region', selection.region);
  if (selection.polygon) query.set('polygon', selection.polygon.map(([lon, lat]) => `${lon.toFixed(4)},${lat.toFixed(4)}`).join(';'));
  else if (selection.bbox) (['west', 'south', 'east', 'north'] as const).forEach((edge, i) => query.set(edge, String(selection.bbox![i])));
  else if (selection.region && selection.state) query.set('state', selection.state);
  if (withDates) { query.set('start', selection.start); query.set('end', selection.end); }
  return query.toString();
}
export const link = (path: string, query = '') => `${BASE}${path}${query ? `?${query}` : ''}`;

async function read<T>(response: Response): Promise<T> {
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = body?.detail;
    throw Object.assign(new Error(typeof detail === 'string' ? detail : 'Fire Atlas could not answer this request.'), { status: response.status });
  }
  return body as T;
}
export async function send<T>(path: string, body?: unknown): Promise<T> {
  return read<T>(await fetch(BASE + path, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body),
  }));
}

const NO_ANSWER = /^(localhost|127\.)/.test(globalThis.location?.hostname ?? '') ? 'Fire Atlas is not running. Start it again, then open this page.' : 'Fire Atlas cannot be reached right now. Check the connection.';
const memory = makeMemory(async (address, signal) => {
  const response = await patient(address, signal);
  return { data: await read<unknown>(response), older: response.headers.get('X-Older') === '1' };
});

export interface Resource<T> { data: T | null; error: string | null; loading: boolean }

/** Loads answers that will probably be needed next, so that they are here when the page opens. The server keeps them for the next visitor too. */
export const askAhead = (addresses: string[], refresh = 0) => memory.ahead(addresses, refresh);

/** Loads an address and keeps the last answer on screen while the next one is on its way. With `lasting`, a page that got no answer goes on loading and asks again by itself. */
export function useApi<T>(address: string | null, refresh = 0, lasting = false): Resource<T> {
  const [turn, setTurn] = useState(0);
  const [state, setState] = useState<Resource<T>>(() => { const known = memory.known(address, refresh) as T | undefined; return { data: known ?? null, error: null, loading: Boolean(address) && known === undefined }; });
  useEffect(() => {
    if (!address) { setState({ data: null, error: null, loading: false }); return; }
    const show = (data: unknown) => setState(now => now.data === data && !now.loading && !now.error ? now : { data: data as T, error: null, loading: false });
    const asked = memory.ask(address, refresh, show);
    if (!asked.going) { show(asked.data); return asked.leave; }
    let open = true, later: number | undefined;
    const done = () => { if (open) { open = false; waiting(-1); } };
    waiting(1);
    setState(previous => ({ ...previous, loading: true, error: null }));
    asked.going.then(data => { if (open) { show(data); setTurn(0); } }).catch((error: Error) => {
      if (open && lasting && mayPass(error)) { later = window.setTimeout(() => setTurn(turn + 1), laterOf(turn)); return; }
      if (open && error.name !== 'AbortError') setState({ data: null, error: error instanceof TypeError ? NO_ANSWER : error.message, loading: false });
    }).finally(done);
    return () => { clearTimeout(later); done(); asked.leave(); };
  }, [address, refresh, turn]);
  return state;
}
