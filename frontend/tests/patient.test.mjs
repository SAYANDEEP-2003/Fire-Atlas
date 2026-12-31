import assert from 'node:assert/strict';
import { test } from 'node:test';
import { isBusy, laterOf, mayPass, patient, pauseOf } from '../src/patient.ts';

const says = (status, after) => new Response(status === 200 ? '{}' : null, { status, headers: after ? { 'Retry-After': after } : {} });
const line = answers => async () => { const next = answers.shift(); if (next instanceof Error) throw next; return next; };

test('a busy server is asked again after the time it names', async () => {
  const waited = [];
  const answer = await patient('/a', undefined, line([says(503, '3'), says(429, '1'), says(200)]), async time => { waited.push(time); });
  assert.equal(answer.status, 200);
  assert.ok(waited.length === 2 && waited[0] >= 3000 && waited[0] <= 4500 && waited[1] >= 1000 && waited[1] <= 1500);
  assert.equal(pauseOf(says(429, '900'), 0), 20_000);
  assert.deepEqual([isBusy(says(503)), isBusy(says(503, '5')), isBusy(says(422))], [false, true, false]);
});

test('it does not ask for ever, and an error that is no crowd comes at once', async () => {
  let asked = 0;
  const answer = await patient('/a', undefined, async () => { asked++; return says(503, '1'); }, async () => undefined);
  assert.deepEqual([answer.status, asked], [503, 5]);
  assert.equal((await patient('/a', undefined, line([says(500)]))).status, 500);
});

test('a server that starts again is found again, and one that stays away is not', async () => {
  const gone = () => new TypeError('Failed to fetch');
  assert.equal((await patient('/a', undefined, line([gone(), gone(), says(200)]), async () => undefined)).status, 200);
  await assert.rejects(patient('/a', undefined, async () => { throw gone(); }, async () => undefined), TypeError);
  const stop = new AbortController();
  await assert.rejects(patient('/a', stop.signal, async () => says(503, '1'), async () => stop.abort()), { name: 'AbortError' });
});

test('a page goes on asking after an error that can pass, and not after a wrong question', () => {
  const error = status => Object.assign(new Error(), { status });
  assert.deepEqual([new TypeError(), error(500), error(503), error(504), error(429), error(422), error(404), new Error(), null].map(mayPass), [true, true, true, true, true, false, false, false, false]);
  assert.deepEqual([0, 1, 2, 3, 4, 50].map(laterOf), [5000, 10_000, 20_000, 40_000, 60_000, 60_000]);
});
