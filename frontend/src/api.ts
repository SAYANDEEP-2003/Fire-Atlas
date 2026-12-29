import { useEffect, useState } from 'react';

export type Bounds = [west: number, south: number, east: number, north: number];
export type Measure = 'harmonized' | 'modis' | 'viirs';
export type Source = 'MODIS' | 'SNPP' | 'NOAA20';
export type Period = 'day' | 'month' | 'year';

export interface Selection {
  region: string | null;
  bbox?: Bounds;
  polygon?: [number, number][];
  start: string;
  end: string;
}
export interface SensorDays { first: string; last: string; days: number; near_real_time_days: number }
export interface Region { code: string; name: string; synthetic: boolean; bbox: Bounds; sensors: Partial<Record<Source, SensorDays>> }
export interface SensorRecord { source: Source; sensor: 'MODIS' | 'VIIRS'; satellite: string; first: string; last: string | null; needs_key: boolean }
export interface Status {
  regions: Region[]; synthetic: boolean; key_configured: boolean; explain_configured: boolean; today: string; records: SensorRecord[];
  import: { running: boolean; message: string; progress: number; error: string | null };
}
export interface Bucket {
  period_start: string; modis: number | null; viirs: number | null; total: number; harmonized: number | null;
  frp_mean_mw: number | null; frp_sum_mw: number; frp_observation_count: number;
  covered_days: number; modis_days: number; viirs_days: number; complete: boolean;
}
export interface Series { period: Period; calibrated: boolean; series: Bucket[]; covered_days: number; data_available: boolean }
export interface Spread { n: number; min: number; p25: number; median: number; p75: number; max: number }
export type Level = 'record_high' | 'well_above' | 'above' | 'normal' | 'below' | 'well_below' | 'record_low' | 'unknown';
export interface Comparison {
  available: boolean; measure: Measure; year: number; month: number; value: number; through_day: number; complete: boolean;
  history: { year: number; value: number }[]; baseline: Spread | null; level: Level; label: string;
  difference_percent: number | null; years_below: number | null;
  conversion_error_percent?: number | null; clear?: boolean | null;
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
  silent_days?: Record<string, number>; modis_used_until: string | null; drift_years_used: boolean; terra_only_scaled: boolean; terra_only_until: string;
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
export interface Summary { lines: string[]; imagery: { day: string; browse_url: string } }

const BASE = '/api/v1';

export function areaQuery(selection: Selection, withDates = true): string {
  const query = new URLSearchParams();
  if (selection.region) query.set('region', selection.region);
  if (selection.polygon) query.set('polygon', selection.polygon.map(([lon, lat]) => `${lon.toFixed(4)},${lat.toFixed(4)}`).join(';'));
  else if (selection.bbox) (['west', 'south', 'east', 'north'] as const).forEach((edge, i) => query.set(edge, String(selection.bbox![i])));
  if (withDates) { query.set('start', selection.start); query.set('end', selection.end); }
  return query.toString();
}
export const link = (path: string, query = '') => `${BASE}${path}${query ? `?${query}` : ''}`;

async function read<T>(response: Response): Promise<T> {
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = body?.detail;
    throw new Error(typeof detail === 'string' ? detail : 'Fire Atlas could not answer this request.');
  }
  return body as T;
}
export async function send<T>(path: string, body?: unknown): Promise<T> {
  return read<T>(await fetch(BASE + path, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body),
  }));
}

export interface Resource<T> { data: T | null; error: string | null; loading: boolean }

/** Loads an address and keeps the last answer on screen while the next one is on its way. */
export function useApi<T>(address: string | null, refresh = 0): Resource<T> {
  const [state, setState] = useState<Resource<T>>({ data: null, error: null, loading: Boolean(address) });
  useEffect(() => {
    if (!address) { setState({ data: null, error: null, loading: false }); return; }
    const controller = new AbortController();
    setState(previous => ({ ...previous, loading: true, error: null }));
    fetch(address, { signal: controller.signal }).then(response => read<T>(response))
      .then(data => setState({ data, error: null, loading: false }))
      .catch((error: Error) => {
        if (error.name === 'AbortError') return;
        const message = error instanceof TypeError ? 'Fire Atlas is not running. Start it again with start.bat.' : error.message;
        setState({ data: null, error: message, loading: false });
      });
    return () => controller.abort();
  }, [address, refresh]);
  return state;
}
