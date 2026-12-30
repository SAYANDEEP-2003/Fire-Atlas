import assert from 'node:assert/strict';
import { test } from 'node:test';
import { buildWorld } from '../src/home/scenes.ts';

const days = (first, last) => Array.from({ length: (Date.parse(last) - Date.parse(first)) / 86400000 + 1 }, (_, i) => i % 7);

test('a year has the same ring however many years are loaded', () => {
  const short = buildWorld([], { first: '2024-03-01', values: days('2024-03-01', '2026-12-28') });
  const whole = buildWorld([], { first: '2000-11-01', values: days('2000-11-01', '2026-12-28') });
  assert.deepEqual([short.first, short.last], [2000, 2026]);
  assert.deepEqual([whole.first, whole.last], [2000, 2026]);
  assert.equal(whole.blank.length, 0);
});

test('days without data are blank and not days without fire', () => {
  const values = days('2024-01-01', '2026-12-28').map((value, i) => i < 366 || i === 500 ? null : value);
  const world = buildWorld([], { first: '2024-01-01', values });
  assert.equal(world.days.length, values.length - 367);
  assert.equal(world.days[0].day, Date.parse('2025-01-01') / 86400000);
  assert.equal(world.blank.length, 2);
  assert.ok(Math.abs(world.blank[0][0] - 2000.83) < .01 && Math.abs(world.blank[0][1] - 2025) < .01);
});

test('the record may begin later than 2000 and run on into later years', () => {
  const world = buildWorld([], { first: '2018-04-01', values: days('2018-04-01', '2028-03-09') }, '2018-04-01');
  assert.deepEqual([world.first, world.last, world.blank.length], [2018, 2028, 0]);
});
