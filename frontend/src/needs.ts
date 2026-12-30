/** What each page asks for, so that it can be asked before the page opens. */
import { areaQuery, link, type Selection } from './api';
import { daysBetween } from './format';

const MEASURES = ['harmonized', 'modis', 'viirs'] as const;
/** The addresses of the Overview page. `last` is the newest day of the record. */
export function overviewNeeds(selection: Selection, last: string) {
  const place = areaQuery(selection, false), short = daysBetween(selection.start, selection.end) <= 62;
  // The comparison is about the month in which the chosen period ends.
  const month = selection.end.slice(0, 7) === last.slice(0, 7) ? '' : `&year=${selection.end.slice(0, 4)}&month=${Number(selection.end.slice(5, 7))}`;
  return { short, earlier: Boolean(month), monthly: link('/series', `${areaQuery(selection)}&period=${short ? 'day' : 'month'}`), history: link('/series', `${place}&period=year`), comparison: link('/compare', place + month),
    seasons: link('/seasons', place), model: link('/harmonization') };
}
/** The addresses of the page of a day. */
export function dayNeeds(selection: Selection, day: string) {
  const place = areaQuery(selection, false), [one, modis, viirs] = MEASURES.map(measure => link('/days', `${place}&measure=${measure}`));
  return { one, modis, viirs, seasons: link('/seasons', place), model: link('/harmonization'), detail: link('/day', `${place}&day=${day}`) };
}
const addresses = (needs: Record<string, string | boolean>) => Object.values(needs).filter((item): item is string => typeof item === 'string');
export const allOf = (...needs: Record<string, string | boolean>[]) => [...new Set(needs.flatMap(addresses))];
