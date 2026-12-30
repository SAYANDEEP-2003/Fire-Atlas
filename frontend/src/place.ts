/** The chosen place: a country ("area"), and inside it all of it, one region, or an area that the reader drew. */
import type { Bounds, Selection } from './api';

export interface Outline { bbox?: Bounds; polygon?: [number, number][] }
/** The last area that was drawn, and the country that it lies in. It stays on offer after another region is chosen. */
export interface Sketch extends Outline { home?: string }
export type Place = Pick<Selection, 'region' | 'state' | 'bbox' | 'polygon' | 'home'>;

export const isDrawn = (place: Outline) => Boolean(place.bbox || place.polygon);
/** The country of a place, also when only a drawn part of it is chosen. Null stands for the whole world. */
export const areaOf = (place: Place): string | null => place.region ?? (isDrawn(place) ? place.home ?? null : null);
const EMPTY = { state: undefined, bbox: undefined, polygon: undefined, home: undefined };
export const placeOf = ({ region, state, bbox, polygon, home }: Place): Place => ({ region, state, bbox, polygon, home });
/** Another country, all of it. */
export const inArea = <T extends Place>(place: T, area: string | null): T => ({ ...place, ...EMPTY, region: area });
/** A region of the same country, by name, or all of it when the name is empty. */
export const inRegion = <T extends Place>(place: T, name: string): T => ({ ...place, ...EMPTY, region: areaOf(place), ...(name ? { state: name } : {}) });
/** A drawn area. The server gets only its corners, so that an area may cross a border. */
export const inDrawing = <T extends Place>(place: T, { bbox, polygon }: Outline, home: string | null): T => ({ ...place, ...EMPTY, region: null, ...(polygon ? { polygon } : { bbox }), ...(home ? { home } : {}) });
/** Whether the drawn area can be chosen here: it lies in this country, or the whole world is chosen. */
export const offers = (place: Place, sketch: Sketch | null): sketch is Sketch => Boolean(sketch && (isDrawn(place) || !areaOf(place) || sketch.home === areaOf(place)));
export const sameOutline = (a: Outline | null, b: Outline | null) => JSON.stringify([a?.bbox, a?.polygon]) === JSON.stringify([b?.bbox, b?.polygon]);
export const samePlace = (a: Place, b: Place) => a.region === b.region && (a.state ?? '') === (b.state ?? '') && sameOutline(a, b);
