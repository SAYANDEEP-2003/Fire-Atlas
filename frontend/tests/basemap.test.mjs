import assert from 'node:assert/strict';
import { test } from 'node:test';
import { BASE_BELOW, BASE_BORDERS, BASE_NAMES, showView } from '../src/map/basemap.ts';

/** A map that only remembers what each layer looks like. */
function pretendMap() {
  const layers = new Map([...BASE_BELOW, ...BASE_BORDERS, ...BASE_NAMES].map(layer => [layer.id, structuredClone(layer)]));
  return { layers, getLayer: id => layers.get(id), setLayoutProperty: (id, name, value) => { (layers.get(id).layout ??= {})[name] = value; }, setPaintProperty: (id, name, value) => {
    const { paint } = layers.get(id); if (value === undefined) delete paint[name]; else paint[name] = value; } };
}
const seen = map => [...map.layers.values()].filter(layer => layer.layout?.visibility !== 'none').map(layer => layer.id);

test('Satellite has every line and every name of Normal', async () => {
  const map = pretendMap();
  await showView(map, 'normal');
  const normal = seen(map);
  await showView(map, 'satellite');
  const sky = seen(map), kind = id => map.layers.get(id).type;
  for (const id of normal) if (kind(id) === 'line' || kind(id) === 'symbol') assert.ok(sky.includes(id), id);
  assert.ok(normal.filter(id => /road|rails|rivers|borders|states/.test(id)).length >= 16 && normal.filter(id => id.startsWith('base-name')).length === 9);
  for (const id of sky) assert.ok(!['fill', 'fill-extrusion'].includes(kind(id)) || id === 'land', `${id} would hide the picture`);
  for (const id of ['line-water', 'line-park', 'line-houses', 'sky-sentinel']) assert.ok(sky.includes(id) && !normal.includes(id), id);
});

test('the zooms stay the same, and Normal gets its own colours back', async () => {
  const map = pretendMap(), before = structuredClone([...map.layers.values()].map(({ id, paint, minzoom, maxzoom }) => ({ id, paint, minzoom, maxzoom })));
  await showView(map, 'satellite');
  const now = [...map.layers.values()];
  assert.deepEqual(now.map(layer => [layer.minzoom, layer.maxzoom]), before.map(layer => [layer.minzoom, layer.maxzoom]));
  assert.notEqual(map.layers.get('base-road-fast').paint['line-color'], before.find(layer => layer.id === 'base-road-fast').paint['line-color']);
  await showView(map, 'normal');
  assert.deepEqual([...map.layers.values()].map(({ id, paint, minzoom, maxzoom }) => ({ id, paint, minzoom, maxzoom })), before);
});
