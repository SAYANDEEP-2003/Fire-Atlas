/** Times in the time zone that the reader chose. The record keeps every time in UTC. */
export interface Clock { time: string; zone: string }
export const ownZone = () => { try { return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'; } catch { return 'UTC'; } };
export function zones(): string[] {
  const all = (Intl as unknown as { supportedValuesOf?: (key: string) => string[] }).supportedValuesOf?.('timeZone') ?? ['Asia/Kolkata', 'Asia/Dhaka', 'Asia/Dubai', 'Europe/London', 'Europe/Berlin', 'America/New_York', 'America/Los_Angeles', 'Australia/Sydney'];
  return [...new Set([ownZone(), 'UTC', ...all])];
}
/** How many minutes a zone is ahead of UTC on a day. */
export function ahead(zone: string, day: string): number {
  try {
    const moment = new Date(`${day}T12:00:00Z`), part = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: zone, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false }).formatToParts(moment).map(item => [item.type, item.value]));
    return Math.round((Date.UTC(Number(part.year), Number(part.month) - 1, Number(part.day), Number(part.hour) % 24, Number(part.minute)) - moment.getTime()) / 60000);
  } catch { return 0; }
}
/** The whole hour in UTC that is nearest to a time in a zone, like 2020-11-05T08. */
export const utcHour = (day: string, time: string, zone: string) => new Date(Math.round((Date.parse(`${day}T00:00:00Z`) + (minutesOf(time) - ahead(zone, day)) * 60000) / 3600000) * 3600000).toISOString().slice(0, 13);
/** 13:30 as 1:30 PM. */
export const clockName = (minutes: number) => { const m = ((Math.round(minutes) % 1440) + 1440) % 1440, h = Math.floor(m / 60); return `${h % 12 || 12}:${String(m % 60).padStart(2, '0')} ${h < 12 ? 'AM' : 'PM'}`; };
export const minutesOf = (time: string) => Number(time.slice(0, 2)) * 60 + Number(time.slice(3, 5));
export const zoneName = (zone: string) => zone === 'Asia/Calcutta' ? 'Asia/Kolkata' : zone.replace(/_/g, ' ');
