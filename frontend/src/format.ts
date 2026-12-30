export const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
export const SHORT_MONTHS = MONTHS.map(name => name.slice(0, 3));

export const number = (value: number | null | undefined, digits = 0) =>
  value == null || !Number.isFinite(value) ? '–' : value.toLocaleString('en', { maximumFractionDigits: digits, minimumFractionDigits: 0 });
/** A short number for an axis or a bar. Below ten it keeps its decimals, so that the steps of a quiet place do not all read 0 and 1. */
export const compact = (value: number) => Math.abs(value) < 10 ? String(Number(value.toFixed(Math.abs(value) < 1 ? 2 : 1))) : Math.abs(value) < 1000 ? number(value) : Intl.NumberFormat('en', { notation: 'compact', maximumFractionDigits: 1 }).format(value);
export const signed = (value: number | null | undefined, digits = 0) => {
  if (value == null || !Number.isFinite(value)) return '–';
  const rounded = Number(value.toFixed(digits));
  return `${rounded > 0 ? '+' : rounded < 0 ? '−' : ''}${number(Math.abs(rounded), digits)}%`;
};
export const day = (iso?: string | null) => iso
  ? new Date(`${iso.slice(0, 10)}T00:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })
  : '–';
/** "Saturday, 14 March 2026" */
export const longDay = (iso: string) => new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
export const monthName = (iso: string) => `${SHORT_MONTHS[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`;
export const daysBetween = (first: string, last: string) => Math.round((Date.parse(last) - Date.parse(first)) / 86400000) + 1;
export const addDays = (iso: string, days: number) => new Date(Date.parse(iso) + days * 86400000).toISOString().slice(0, 10);

/** Reads "west, south, east, north", or "latitude, longitude" as the square of one degree around that point. Returns a message when it cannot be used. */
export function parseBounds(text: string): [number, number, number, number] | string {
  const parts = text.split(/[,\s]+/).filter(Boolean).map(Number);
  if (![2, 4].includes(parts.length) || parts.some(part => !Number.isFinite(part))) return 'Write a latitude and a longitude, or four edges: west, south, east, north.';
  if (parts.length === 2) {
    const [latitude, longitude] = parts, about = (at: number, most: number): [number, number] => { const low = Math.min(Math.max(at - .5, -most), most - 1); return [low, low + 1]; };
    if (Math.abs(latitude) > 90 || Math.abs(longitude) > 180) return 'Latitude runs from −90 to 90 and comes first. Longitude runs from −180 to 180.';
    const [west, east] = about(longitude, 180), [south, north] = about(latitude, 90);
    return [west, south, east, north];
  }
  const [west, south, east, north] = parts;
  if (west < -180 || east > 180 || south < -90 || north > 90) return 'Longitude runs from −180 to 180 and latitude from −90 to 90.';
  if (west >= east || south >= north) return 'West must be less than east, and south less than north.';
  return [west, south, east, north];
}

/** "03-04" as "4 March". The year does not matter. */
export const dateName = (monthDay: string) => `${Number(monthDay.slice(3))} ${MONTHS[Number(monthDay.slice(0, 2)) - 1]}`;
/** 0 for 1 January to 364 for 31 December. 29 February counts with the 28th. */
export function dateIndex(iso: string): number {
  const monthDay = iso.slice(-5) === '02-29' ? '02-28' : iso.slice(-5);
  return Math.round((Date.parse(`2001-${monthDay}`) - Date.parse('2001-01-01')) / 86400000);
}
/** Where a day stands among other years, in words. ``rank`` runs from 0 (all other years had more) to 100. */
export const rankName = (rank: number | null) => rank == null ? 'cannot be compared yet'
  : rank >= 97 ? 'more than nearly every other year' : rank >= 80 ? 'more than most years' : rank <= 3 ? 'less than nearly every other year'
    : rank <= 20 ? 'less than most years' : 'about usual';
