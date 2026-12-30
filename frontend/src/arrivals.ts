/** A satellite whose first record falls in one of the years of a chart. */
export interface Arrival { year: string; name: string; row: number }

const LETTER = 6.6;  // Width of a letter at 11 px, rounded up.
const NARROW = 250;  // Width of the bars on a small phone.

/**
 * The years in which a satellite joined the ones that were there already, for the names above the bars.
 * A satellite is left out when its own first year is not among the years: the first stored day is then
 * only where the import has got to. Two names never meet, because a name that has no room moves up a row.
 */
export function arrivals(records: { satellite: string; first: string }[], years: string[]): Arrival[] {
  const names = new Map<string, string[]>();
  for (const { satellite, first } of records) {
    const year = first.slice(0, 4);
    if (years.includes(year)) names.set(year, [...names.get(year) ?? [], satellite]);
  }
  const ends: number[] = [];  // Where the last name of each row ends.
  return [...names].sort(([a], [b]) => a < b ? -1 : 1).map(([year, list]) => {
    const name = list.join(', '), half = name.length * LETTER / 2, middle = (years.indexOf(year) + .5) * NARROW / years.length;
    const free = ends.findIndex(end => end + 8 <= middle - half), row = free < 0 ? ends.length : free;
    ends[row] = middle + half;
    return { year, name, row };
  });
}
