/**
 * What lies under the fire.
 *
 * Normal: a street map with rivers, towns, roads and, close by, single buildings. It is drawn here from the open tiles of
 * OpenFreeMap, which hold what OpenStreetMap knows. Satellite: NASA's Blue Marble from far away and pictures of Sentinel-2
 * nearer, both free. Close by, MapTiler's sharper pictures lie over them when the server has a key for them. The same roads,
 * rivers, borders and names as in Normal lie over the pictures, from the same zoom on, in colours that can be read there.
 *
 * The outlines of the countries always come from Fire Atlas itself, so the map stands even when no other site answers.
 */
import type { LayerSpecification, Map as Engine, SourceSpecification } from 'maplibre-gl';

export type MapView = 'normal' | 'satellite';
export const STREETS = 'https://tiles.openfreemap.org/planet', LETTERS = 'https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf';
const EMPTY = { type: 'FeatureCollection' as const, features: [] };

const SENTINEL = 'https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg';
export const BASE_SOURCES: Record<string, SourceSpecification> = {
  land: { type: 'geojson', data: EMPTY, attribution: 'Outlines: Natural Earth' },
  streets: { type: 'vector', url: STREETS, attribution: '<a href="https://openfreemap.org">OpenFreeMap</a> © <a href="https://openmaptiles.org">OpenMapTiles</a> Data from <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' },
  marble: { type: 'raster', tileSize: 256, maxzoom: 8, attribution: 'NASA Blue Marble',
    tiles: ['https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/BlueMarble_ShadedRelief_Bathymetry/default/GoogleMapsCompatible_Level8/{z}/{y}/{x}.jpeg'] },
  sentinel: { type: 'raster', tileSize: 256, maxzoom: 14, attribution: '<a href="https://s2maps.eu">Sentinel-2 cloudless</a> by EOX IT Services GmbH (contains modified Copernicus Sentinel data 2016 and 2017)',
    tiles: [SENTINEL] },
  // Four small pictures of the whole Earth. They load first and lie under the others, so that no side of the globe is empty while its sharp pictures come.
  far: { type: 'raster', tileSize: 256, maxzoom: 1, tiles: [SENTINEL] },
};

const at = (...stops: [number, number][]) => ['interpolate', ['exponential', 1.4], ['zoom'], ...stops.flat()] as any;
const NAME = ['coalesce', ['get', 'name:en'], ['get', 'name:latin'], ['get', 'name']] as any;
const CLASS = ['get', 'class'] as any;
const only = (...classes: string[]) => ['match', CLASS, classes, true, false] as any;
/** The roads from small to large: name, kinds in the tiles, the zoom from which they show, colour, and width at zoom 8, 12 and 18. */
const ROADS: [string, string[], number, string, number, number, number][] = [
  ['path', ['path', 'track'], 14, '#4b5a6a', .3, .6, 4], ['small', ['minor', 'service'], 12.5, '#5b6b7c', .2, .8, 13], ['town', ['tertiary', 'busway'], 11, '#68788a', .3, 1.4, 17],
  ['second', ['secondary'], 9, '#7c8590', .6, 2, 20], ['main', ['primary', 'trunk'], 6.5, '#a39877', 1, 2.8, 23], ['fast', ['motorway'], 5, '#c9ad6d', 1.4, 3.6, 26],
];
const road = ([id, kinds, from, color, a, b, c]: typeof ROADS[number]): LayerSpecification[] => [
  { id: `base-road-${id}-edge`, type: 'line', source: 'streets', 'source-layer': 'transportation', minzoom: Math.max(11, from), filter: only(...kinds), layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#0d1722', 'line-width': at([11, b + .8], [18, c + 3]) } },
  { id: `base-road-${id}`, type: 'line', source: 'streets', 'source-layer': 'transportation', minzoom: from, filter: only(...kinds), layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': color, 'line-width': at([8, a], [12, b], [18, c]), ...(id === 'path' ? { 'line-dasharray': [2, 1.5] } : {}) } },
];

/** Under the fire. */
export const BASE_BELOW: LayerSpecification[] = [
  { id: 'sea', type: 'background', paint: { 'background-color': '#0b1521' } },
  { id: 'land', type: 'fill', source: 'land', paint: { 'fill-color': '#1b2938', 'fill-antialias': true } },
  { id: 'sky-far', type: 'raster', source: 'far', layout: { visibility: 'none' }, paint: { 'raster-fade-duration': 0 } },
  { id: 'sky-marble', type: 'raster', source: 'marble', layout: { visibility: 'none' }, paint: { 'raster-saturation': -.08, 'raster-brightness-max': .92 } },
  { id: 'sky-sentinel', type: 'raster', source: 'sentinel', minzoom: 6, layout: { visibility: 'none' }, paint: { 'raster-opacity': ['interpolate', ['linear'], ['zoom'], 6, 0, 7.2, 1] as any } },
  { id: 'base-green', type: 'fill', source: 'streets', 'source-layer': 'landcover', minzoom: 6, filter: only('wood', 'grass', 'wetland'), paint: { 'fill-color': ['match', CLASS, 'wood', '#1d3a30', 'wetland', '#1b3a40', '#22392f'] as any, 'fill-opacity': at([6, 0], [8, .55]) } },
  { id: 'base-sand', type: 'fill', source: 'streets', 'source-layer': 'landcover', minzoom: 6, filter: only('sand', 'rock', 'ice'), paint: { 'fill-color': ['match', CLASS, 'ice', '#5b7285', '#3a372f'] as any, 'fill-opacity': at([6, 0], [8, .5]) } },
  { id: 'base-built', type: 'fill', source: 'streets', 'source-layer': 'landuse', minzoom: 6, filter: only('residential', 'suburb', 'neighbourhood', 'commercial', 'industrial', 'retail'), paint: { 'fill-color': ['match', CLASS, 'industrial', '#3b3a45', 'commercial', '#3a4150', 'retail', '#3a4150', '#2b3a4a'] as any, 'fill-opacity': at([6, .2], [9, .8]) } },
  { id: 'base-park', type: 'fill', source: 'streets', 'source-layer': 'park', minzoom: 9, paint: { 'fill-color': '#1d4034', 'fill-opacity': .5 } },
  { id: 'base-water', type: 'fill', source: 'streets', 'source-layer': 'water', minzoom: 3, filter: ['!=', CLASS, 'ocean'] as any, paint: { 'fill-color': '#153a57' } },
  { id: 'base-sea', type: 'fill', source: 'streets', 'source-layer': 'water', minzoom: 6, filter: ['==', CLASS, 'ocean'] as any, paint: { 'fill-color': '#0b1521' } },
  { id: 'base-rivers', type: 'line', source: 'streets', 'source-layer': 'waterway', minzoom: 4, filter: ['any', ['==', CLASS, 'river'], ['>=', ['zoom'], 11]] as any, layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#2f6f9b', 'line-width': at([4, .5], [9, 1.6], [14, 4]) } },
  ...ROADS.map(item => road(item)[0]), ...ROADS.map(item => road(item)[1]),
  { id: 'base-rails', type: 'line', source: 'streets', 'source-layer': 'transportation', minzoom: 9, filter: only('rail', 'transit'), paint: { 'line-color': '#7d8a99', 'line-width': at([9, .6], [16, 2]), 'line-dasharray': [4, 2.5], 'line-opacity': .7 } },
  { id: 'base-runway', type: 'line', source: 'streets', 'source-layer': 'aeroway', minzoom: 11, filter: only('runway', 'taxiway'), paint: { 'line-color': '#56657a', 'line-width': at([11, 2], [16, 26]) } },
  // Only over a picture from space: what Normal fills with a colour gets a line around it, so that the picture stays in sight.
  { id: 'line-water', type: 'line', source: 'streets', 'source-layer': 'water', minzoom: 6, layout: { visibility: 'none', 'line-join': 'round' }, paint: { 'line-color': '#8fd2f7', 'line-width': at([6, .5], [14, 1.6]), 'line-opacity': .8 } },
  { id: 'line-park', type: 'line', source: 'streets', 'source-layer': 'park', minzoom: 9, layout: { visibility: 'none' }, paint: { 'line-color': '#a8e6a1', 'line-width': at([9, .8], [16, 2]), 'line-dasharray': [3, 2], 'line-opacity': .85 } },
  { id: 'line-houses', type: 'line', source: 'streets', 'source-layer': 'building', minzoom: 14.5, layout: { visibility: 'none' }, paint: { 'line-color': '#ffffff', 'line-width': at([14.5, .4], [18, 1.2]), 'line-opacity': ['interpolate', ['linear'], ['zoom'], 14.5, 0, 15.5, .5] as any } },
  // Buildings lie flat at first and stand up a little when the reader comes very close.
  { id: 'base-houses', type: 'fill-extrusion', source: 'streets', 'source-layer': 'building', minzoom: 13, filter: ['!=', ['get', 'hide_3d'], true] as any,
    paint: { 'fill-extrusion-color': ['interpolate', ['linear'], ['coalesce', ['get', 'render_height'], 5], 0, '#3b4c5f', 40, '#526a83', 200, '#7f9bb5'] as any,
      'fill-extrusion-height': ['interpolate', ['linear'], ['zoom'], 14.5, 0, 16, ['coalesce', ['get', 'render_height'], 5]] as any, 'fill-extrusion-base': ['interpolate', ['linear'], ['zoom'], 14.5, 0, 16, ['coalesce', ['get', 'render_min_height'], 0]] as any,
      'fill-extrusion-opacity': ['interpolate', ['linear'], ['zoom'], 13, 0, 14, .85] as any } },
];
const words = (id: string, layer: string, size: any, color: string, more: Record<string, any> = {}): LayerSpecification => ({
  id: `base-name-${id}`, type: 'symbol', source: 'streets', 'source-layer': layer, ...more,
  layout: { 'text-field': NAME, 'text-font': more.bold ? ['Noto Sans Bold'] : more.slanted ? ['Noto Sans Italic'] : ['Noto Sans Regular'], 'text-size': size, 'text-max-width': 8, 'text-padding': 3, ...more.layout },
  paint: { 'text-color': color, 'text-halo-color': '#0b1521', 'text-halo-width': 1.4, ...more.paint },
} as LayerSpecification);
const spec = (layer: any) => { const { bold: _, slanted: __, ...rest } = layer; return rest as LayerSpecification; };
/** Over the fire: borders, and names that keep out of each other's way. */
export const BASE_BORDERS: LayerSpecification[] = [
  { id: 'base-states', type: 'line', source: 'streets', 'source-layer': 'boundary', minzoom: 3.6, filter: ['all', ['==', ['get', 'admin_level'], 4], ['!=', ['get', 'maritime'], 1], ['!=', ['get', 'disputed'], 1]] as any, paint: { 'line-color': '#8ba3b8', 'line-width': at([4, .5], [10, 1.6]), 'line-dasharray': [4, 2], 'line-opacity': ['interpolate', ['linear'], ['zoom'], 3.6, 0, 5, .7] as any } },
  { id: 'borders', type: 'line', source: 'land', paint: { 'line-color': '#5c7891', 'line-width': ['interpolate', ['linear'], ['zoom'], 1, .5, 6, 1.3] as any, 'line-opacity': ['interpolate', ['linear'], ['zoom'], 8, 1, 11, .35] as any } },
];
export const BASE_NAMES: LayerSpecification[] = [
  words('street', 'transportation_name', at([13, 10], [18, 14]), '#cfd6dd', { minzoom: 13, filter: only('primary', 'secondary', 'tertiary', 'minor', 'service', 'trunk', 'motorway'), layout: { 'symbol-placement': 'line', 'text-max-angle': 30 } }),
  words('house', 'poi', 11, '#a9bccd', { minzoom: 15.5, filter: ['<=', ['get', 'rank'], 14], layout: { 'text-anchor': 'top' } }),
  words('river', 'waterway', 11.5, '#8cc6ea', { minzoom: 8, slanted: true, filter: ['==', CLASS, 'river'], layout: { 'symbol-placement': 'line', 'symbol-spacing': 400 } }),
  words('lake', 'water_name', 11.5, '#8cc6ea', { minzoom: 7, slanted: true, filter: ['==', CLASS, 'lake'] }),
  words('suburb', 'place', at([11, 10], [15, 13]), '#b8c7d5', { minzoom: 11, filter: only('suburb', 'neighbourhood', 'quarter', 'hamlet') }),
  words('village', 'place', at([10, 10], [15, 14]), '#ccd6df', { minzoom: 9.5, filter: only('village') }),
  words('town', 'place', at([7, 11], [14, 17]), '#e6e2d8', { minzoom: 6.8, filter: only('town') }),
  words('state', 'place', at([4, 10], [7, 14]), '#a9bccd', { minzoom: 4.2, maxzoom: 8, filter: only('state', 'province'), layout: { 'text-transform': 'uppercase', 'text-letter-spacing': .12, 'symbol-sort-key': ['coalesce', ['get', 'rank'], 9] } }),
  words('city', 'place', at([4, 11.5], [8, 16], [14, 22]), '#fffaf0', { minzoom: 4, bold: true, filter: ['all', only('city'), ['<=', ['coalesce', ['get', 'rank'], 9], ['step', ['zoom'], 3, 5, 6, 6, 9, 7, 20]]], layout: { 'symbol-sort-key': ['coalesce', ['get', 'rank'], 9] } }),
].map(spec);

const IDS = [...BASE_BELOW, ...BASE_BORDERS, ...BASE_NAMES].map(layer => layer.id);
const SKY = ['sky-far', 'sky-marble', 'sky-sentinel'];
/** Areas filled with a colour. They would hide a picture from space. */
const FILLED = ['base-green', 'base-sand', 'base-built', 'base-park', 'base-water', 'base-sea', 'base-houses'];
/** Colours that can be read on a picture from space, bright or dark, and paler than any fire. Everything else about these layers is as in Normal. */
const ON_PICTURE: Record<string, Record<string, unknown>> = {
  'base-rivers': { 'line-color': '#7fcdf8', 'line-opacity': .9 }, 'base-rails': { 'line-color': '#f1edf7', 'line-opacity': .85 }, 'base-runway': { 'line-color': '#dfe7ef', 'line-opacity': .5 },
  'base-road-path': { 'line-color': '#d9cfb8' }, 'base-road-small': { 'line-color': '#dcd8ce' }, 'base-road-town': { 'line-color': '#efebe0' },
  'base-road-second': { 'line-color': '#ebe3cd' }, 'base-road-main': { 'line-color': '#efe3b8' }, 'base-road-fast': { 'line-color': '#f3dc97' },
  'base-states': { 'line-color': '#fff6df' }, borders: { 'line-color': '#fff6df' },
  'base-name-street': { 'text-color': '#ffffff' }, 'base-name-house': { 'text-color': '#ffe9c4' }, 'base-name-river': { 'text-color': '#b5e4ff' }, 'base-name-lake': { 'text-color': '#b5e4ff' }, 'base-name-suburb': { 'text-color': '#f0f4f8' },
  'base-name-village': { 'text-color': '#ffffff' }, 'base-name-town': { 'text-color': '#ffffff' }, 'base-name-state': { 'text-color': '#fff3d6' }, 'base-name-city': { 'text-color': '#ffffff' },
};
for (const { id } of BASE_NAMES) Object.assign(ON_PICTURE[id], { 'text-halo-color': 'rgba(5, 10, 16, .92)', 'text-halo-width': 1.9 });
const PAINT = new Map([...BASE_BELOW, ...BASE_BORDERS, ...BASE_NAMES].map(layer => [layer.id, layer.paint as Record<string, unknown>]));


/**
 * MapTiler's sharper pictures, for a server that has a key. The free plan gives 100,000 requests a month, so they come only from
 * SHARP_FROM on, where Sentinel-2 begins to blur. Sentinel-2 stays under them, and is what one sees when MapTiler does not answer.
 */
export const SHARP_FROM = 11;
const MAPTILER = 'https://api.maptiler.com/tiles/satellite-v2/tiles.json';
let sharp: Promise<{ tiles: string[]; maxzoom?: number; tileSize?: number }> | null = null;
/** Set once MapTiler has refused, for example because the month is used up. It is not asked again until the next visit. */
let refused = false;
async function addSharp(map: Engine, key: string): Promise<boolean> {
  if (refused) return false;
  if (map.getLayer('sky-sharp')) return true;
  sharp ??= fetch(`${MAPTILER}?key=${encodeURIComponent(key)}`).then(async answer => { if (!answer.ok) throw new Error(`MapTiler answered with ${answer.status}.`); return answer.json(); });
  try {
    const { tiles, maxzoom = 20, tileSize = 512 } = await sharp;
    if (map.getLayer('sky-sharp')) return true;
    map.addSource('maptiler', { type: 'raster', tiles, tileSize, minzoom: SHARP_FROM - 1, maxzoom, attribution: '<a href="https://www.maptiler.com/copyright/">© MapTiler</a> <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>' });
    map.addLayer({ id: 'sky-sharp', type: 'raster', source: 'maptiler', minzoom: SHARP_FROM, layout: { visibility: 'none' }, paint: { 'raster-opacity': ['interpolate', ['linear'], ['zoom'], SHARP_FROM, 0, SHARP_FROM + .6, 1] as any } }, 'base-green');
    return true;
  } catch { refused = true; return false; }
}
let misses = 0;
/** MapTiler refused a picture, or several in a row did not come: the free pictures stay alone. Gives true when it is switched off. */
export function sharpFailed(map: Engine, status?: number): boolean {
  misses++;
  if (!(status === 401 || status === 403 || status === 429 || misses >= 12)) return false;
  refused = true;
  if (map.getLayer('sky-sharp')) map.setLayoutProperty('sky-sharp', 'visibility', 'none');
  return true;
}
/** NASA's pictures of the whole globe do not come: Sentinel-2 knows every side of the Earth too, and takes their place. */
export function withoutMarble(map: Engine): void {
  map.setLayerZoomRange('sky-sentinel', 0, 24);
  map.setPaintProperty('sky-sentinel', 'raster-opacity', 1);
}
export const sharpArrived = () => { misses = 0; };

/** Puts one of the two views under the fire. Gives whether MapTiler's pictures are part of it. */
export async function showView(map: Engine, view: MapView, key?: string | null, wanted: () => boolean = () => true): Promise<boolean> {
  const show = (id: string, on: boolean) => { if (map.getLayer(id)) map.setLayoutProperty(id, 'visibility', on ? 'visible' : 'none'); };
  const sky = view === 'satellite';
  // Both views have the same roads, rivers, borders and names. The free pictures stand at once, and do not wait for MapTiler.
  for (const id of IDS) if (id !== 'sea' && id !== 'land' && id !== 'borders') show(id, SKY.includes(id) || id.startsWith('line-') ? sky : !sky || !FILLED.includes(id));
  for (const [id, colours] of Object.entries(ON_PICTURE)) if (map.getLayer(id)) for (const [name, value] of Object.entries(colours)) map.setPaintProperty(id, name as any, sky ? value : PAINT.get(id)?.[name]);
  show('sky-sharp', false);
  const good = sky && Boolean(key) && await addSharp(map, key!) && wanted();
  if (good) show('sky-sharp', true);
  return good;
}

export interface MapFrom { what: string; name: string; link: string; note: string }
/** Where the picture on the screen comes from, for the button under plus and minus. It names only what this view shows. */
export function sourcesOf(view: MapView, zoom: number, sharp: boolean): MapFrom[] {
  const list: MapFrom[] = [];
  if (view === 'satellite') {
    if (zoom < 7) list.push({ what: 'Satellite picture', name: 'NASA Blue Marble', link: 'https://visibleearth.nasa.gov/collection/1484/blue-marble', note: 'from NASA GIBS' });
    if (zoom >= 6 && !sharp) list.push({ what: 'Satellite picture', name: 'Sentinel-2 cloudless', link: 'https://s2maps.eu', note: 'by EOX IT Services GmbH, contains modified Copernicus Sentinel data 2016 and 2017' });
    if (sharp) list.push({ what: 'Satellite picture', name: 'MapTiler', link: 'https://www.maptiler.com/copyright/', note: '© MapTiler' });
  }
  if (zoom >= 3) list.push({ what: 'Streets, rivers and names', name: 'OpenStreetMap', link: 'https://www.openstreetmap.org/copyright', note: 'the free world map. © OpenStreetMap contributors, © OpenMapTiles, served by OpenFreeMap' });
  list.push({ what: 'Country outlines', name: 'Natural Earth', link: 'https://www.naturalearthdata.com', note: 'free for everyone' });
  list.push({ what: 'Fire', name: 'NASA FIRMS', link: 'https://firms.modaps.eosdis.nasa.gov', note: 'hot spots of MODIS and VIIRS' });
  return list;
}
