import { number } from './format.ts';

const ENOUGH = 50;        // hot spots of MODIS. A few prove nothing.

/**
 * Whether MODIS saw at least twice as much as one scale says, in a time in which one scale follows VIIRS.
 * The two pass at different hours since 2023. Where people burn after the early afternoon, as in Punjab, one scale is too low.
 * The server says the same of a month in `later_fires` of a comparison.
 */
export const isLate = (start: string, modis: number | null, one: number | null) =>
  start >= '2023-01-01' && modis != null && one != null && modis >= ENOUGH && modis >= 2 * one;

export const lateText = (modis: number, one: number) => `MODIS alone reported ${number(modis)} hot spots${one > 0 ? `, ${number(modis / one, 1)} times as many` : ''}. Since 2023 one scale follows VIIRS, which looks in the early afternoon and at night. Where people burn later in the day, VIIRS misses it, so a low figure here does not prove that less burned.`;

/** "had far less fire than usual" as "had far fewer hot spots than usual on one scale". */
export const countedLess = (text: string) => /less fire|least fire/.test(text) ? `${text.replace('less fire', 'fewer hot spots').replace('least fire', 'fewest hot spots')}, on one scale` : text;
