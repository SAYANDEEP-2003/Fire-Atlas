import type { Bounds, Selection } from './api';
import type { PageName } from './pages/types';

const PAGES: PageName[] = ['home', 'overview', 'map', 'calendar', 'day', 'compare', 'scale', 'downloads'];
const DAY = /^\d{4}-\d\d-\d\d$/;

export interface Place { page: PageName; selection: Selection | null; day?: string | null }

/** Reads the page and the chosen area and dates from the part of the address after "#". */
export function readAddress(hash: string): Place {
  const [name, query = ''] = hash.replace(/^#/, '').split('?');
  const values = new URLSearchParams(query);
  const day = DAY.test(values.get('day') ?? '') && !Number.isNaN(Date.parse(values.get('day')!)) ? values.get('day') : null;
  const asked = PAGES.find(item => item === name) ?? 'home';
  const page = asked === 'day' && !day ? 'calendar' : asked;
  const start = values.get('start') ?? '', end = values.get('end') ?? '';
  if (!DAY.test(start) || !DAY.test(end) || start > end) return { page, selection: null, day };
  const box = values.get('box')?.split(',').map(Number);
  const polygon = values.get('polygon')?.split(';').map(pair => pair.split(',').map(Number) as [number, number]);
  const goodBox = box?.length === 4 && box.every(Number.isFinite) && box[0] < box[2] && box[1] < box[3];
  const goodPolygon = polygon && polygon.length >= 3 && polygon.every(point => point.length === 2 && point.every(Number.isFinite));
  const state = values.get('state'), home = values.get('in');
  return { page, day, selection: { region: values.get('region'), start, end, ...(state && values.get('region') ? { state } : {}), ...(goodPolygon ? { polygon } : goodBox ? { bbox: box as Bounds } : {}), ...(home && !values.get('region') && (goodPolygon || goodBox) ? { home } : {}) } };
}

/** The address of a page with its area and dates, so that a link opens the same view. */
export function writeAddress({ page, selection, day }: Place): string {
  if (!selection) return page === 'day' ? `#day?day=${day}` : `#${page}`;
  const parts = [`start=${selection.start}`, `end=${selection.end}`];
  if (selection.region) parts.unshift(`region=${encodeURIComponent(selection.region)}`);
  if (selection.region && selection.state && !selection.polygon && !selection.bbox) parts.push(`state=${encodeURIComponent(selection.state)}`);
  if (selection.polygon) parts.push(`polygon=${selection.polygon.map(([lon, lat]) => `${lon.toFixed(3)},${lat.toFixed(3)}`).join(';')}`);
  else if (selection.bbox) parts.push(`box=${selection.bbox.join(',')}`);
  if (selection.home && !selection.region && (selection.polygon || selection.bbox)) parts.push(`in=${encodeURIComponent(selection.home)}`);
  if (page === 'day') parts.push(`day=${day}`);
  return `#${page}?${parts.join('&')}`;
}
