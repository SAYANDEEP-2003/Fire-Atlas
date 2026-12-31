import type { SensorDays, SensorRecord, SourceModel, Status } from './api';
import { day, daysBetween, monthName, number } from './format.ts';

/** What the page knows about one satellite in one country: the days that are stored, and NASA's record of it. */
export interface Known { satellite: string; place: string; stored?: SensorDays; record?: SensorRecord; loading?: boolean; failed?: boolean }

export const LEAST_SHARED = 330;        // days that both sensors have to see before a scale is made, as in the back end

/** The stored days of a satellite. For the whole world they reach from the first to the last day of any country. */
export function storedDays(status: Pick<Status, 'regions'>, source: SensorRecord['source'], region: string | null): SensorDays | undefined {
  const all = status.regions.filter(item => !region || item.code === region).map(item => item.sensors[source]).filter((item): item is SensorDays => Boolean(item?.days));
  return all.length ? { first: all.reduce((least, item) => item.first < least ? item.first : least, all[0].first), last: all.reduce((most, item) => item.last > most ? item.last : most, all[0].last),
    days: Math.max(...all.map(item => item.days)), near_real_time_days: 0 } : undefined;
}

/** The part of the stored days that lies inside the record of this satellite. Terra and Aqua are stored together, and Aqua begins later. */
function own({ stored, record }: Known): [string, string] | null {
  if (!stored) return null;
  const first = record && record.first > stored.first ? record.first : stored.first, last = record?.last && record.last < stored.last ? record.last : stored.last;
  return first <= last ? [first, last] : null;
}

/** Why a satellite has no hot spots to show in this place. Only says what is known. */
export function whyNoCount(known: Known): string {
  const { satellite, place, stored, record, loading, failed } = known, days = own(known);
  if (failed) return 'The server did not answer, so the reason is not known right now.';
  if (loading) return 'Still being worked out. The figure appears in a moment.';
  if (!stored) return `No data of ${satellite} is loaded for ${place} yet${record ? `. NASA’s record of it begins on ${day(record.first)}` : ''}.`;
  if (!days) return record && stored.last < record.first ? `${satellite} was not measuring yet: its record begins on ${day(record.first)}, and the loaded days end on ${day(stored.last)}.`
    : `${satellite} had stopped: its record ends on ${day(record?.last)}, and the loaded days begin on ${day(stored.first)}.`;
  return `${satellite} saw no fire in ${place} on the loaded days, ${day(days[0])} to ${day(days[1])}.`;
}

/** Why a share of all MODIS hot spots, or a comparison of Aqua with Terra, cannot be worked out. */
export function whyNoPair(terra: Known, aqua: Known, seen: { terra: boolean; aqua: boolean }): string {
  const missing = !own(aqua) || !seen.aqua ? aqua : !own(terra) || !seen.terra ? terra : null;
  return terra.failed || terra.loading ? whyNoCount(terra) : missing ? whyNoCount(missing) : `On no loaded day did both Terra and Aqua see fire in ${terra.place}.`;
}

/** Why a VIIRS satellite cannot be compared with MODIS. The comparison is made for all places together. */
export function whyNoScale(name: string, facts: Pick<SourceModel, 'overlap_days' | 'calibrated' | 'calibration_years' | 'viirs_per_modis' | 'validation'>, viirs?: SensorDays, modis?: SensorDays): string {
  const absent = [!viirs && name, !modis && 'MODIS'].filter(Boolean);
  if (!facts.overlap_days) return absent.length ? `No data of ${absent.join(' and ')} is loaded yet, so there is nothing to compare.` : `No day is loaded yet that both ${name} and MODIS saw.`;
  if (facts.overlap_days < LEAST_SHARED) return `Only ${number(facts.overlap_days)} loaded day${facts.overlap_days === 1 ? ' was' : 's were'} seen by both ${name} and MODIS. The comparison needs at least ${LEAST_SHARED}.`;
  if (facts.viirs_per_modis == null) return `The days that both ${name} and MODIS saw are loaded, but not compared yet, or they hold too little fire.`;
  if (facts.calibration_years.length < 2) return `The test leaves out one year and checks it with the others, so it needs two years seen by both. ${facts.calibration_years.length ? `Only ${facts.calibration_years[0]} is` : 'None is'} loaded so far.`;
  return facts.validation ? 'MODIS saw too little fire in the tested months to work this out.' : 'The test has not run yet on the loaded years.';
}

/** In a table or beside a chart: a few words in place of a figure for one month of one sensor. */
export function whyNoMonth(month: string, begins: string | undefined, ends: string | null | undefined, stored: SensorDays | undefined): string {
  const next = `${month.slice(0, 7)}-31`;
  if (begins && next < begins) return 'not measuring yet';
  if (ends && month > ends) return 'has stopped';
  if (!stored || next < stored.first || month > stored.last) return 'not loaded yet';
  return 'no data that month';
}

/** The months without a figure of one sensor, as "Nov 2000 to Dec 2011: not measuring yet". */
export function gapsOf(months: { month: string; missing: boolean }[], reason: (month: string) => string): string[] {
  const parts: { first: string; last: string; why: string }[] = [];
  let open = false;
  for (const { month, missing } of months) {
    const why = missing ? reason(month) : '', now = parts[parts.length - 1];
    if (missing && open && now.why === why) now.last = month; else if (missing) parts.push({ first: month, last: month, why });
    open = missing;
  }
  return parts.map(({ first, last, why }) => `${monthName(first)}${last > first ? ` to ${monthName(last)}` : ''}: ${why}`);
}

/** Why a satellite has no point in the chart of full years. */
export function whyNoYear(known: Known, count: number): string {
  const days = own(known);
  return !days || !count ? whyNoCount(known) : `${known.satellite} has no full year from January to December loaded yet: only ${day(days[0])} to ${day(days[1])}${daysBetween(...days) > 366 ? ', and the first month of its record does not count' : ''}.`;
}
