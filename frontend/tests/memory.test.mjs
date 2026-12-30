import assert from 'node:assert/strict';
import { test } from 'node:test';
import { makeMemory } from '../src/memory.ts';

const pause = (time = 0) => new Promise(done => setTimeout(done, time));
/** A pretend server: `say` gives the next answers, and `asked` holds every question. */
function server(...say) {
  const asked = [], signals = [];
  const load = async (address, signal) => { asked.push(address); signals.push(signal); await pause(2); const next = say.length > 1 ? say.shift() : say[0]; if (next instanceof Error) throw next; return { older: false, ...next }; };
  return { asked, signals, load };
}

test('a page that was open before opens at once', async () => {
  const { asked, load } = server({ data: 'one' }), memory = makeMemory(load);
  const first = memory.ask('/a', 0, () => {});
  assert.equal(await first.going, 'one'); first.leave();
  assert.equal(memory.known('/a', 0), 'one');
  assert.equal(memory.ask('/a', 0, () => {}).going, undefined);
  assert.equal(memory.known('/a', 1), undefined);              // new data asks again
  assert.equal(asked.length, 1);
});

test('what is asked ahead is on its way once', async () => {
  const { asked, signals, load } = server({ data: 5 }), memory = makeMemory(load);
  memory.ahead(['/a', '/a', '/b'], 0);
  const page = memory.ask('/a', 0, () => {});
  page.leave();                                                // the page is left, but the answer may still be needed
  await pause(8);
  assert.deepEqual(asked, ['/a', '/b']);
  assert.equal(signals[0].aborted, false);
  assert.equal(memory.known('/a', 0), 5);
});

test('a question that nobody waits for is stopped', () => {
  const { signals, load } = server({ data: 1 }), memory = makeMemory(load);
  const one = memory.ask('/a', 0, () => {}), two = memory.ask('/a', 0, () => {});
  one.leave(); assert.equal(signals[0].aborted, false);
  two.leave(); assert.equal(signals[0].aborted, true);
  assert.equal(memory.known('/a', 0), undefined);
});

test('an older answer is followed by the newer one', async () => {
  const { asked, load } = server({ data: 'old', older: true }, { data: 'old', older: true }, { data: 'new' }), memory = makeMemory(load, Date.now, [5, 5, 5]), told = [];
  const page = memory.ask('/a', 0, data => told.push(data));
  assert.equal(await page.going, 'old');
  await pause(60);
  assert.deepEqual(told, ['new']); assert.equal(asked.length, 3); assert.equal(memory.known('/a', 0), 'new');
});

test('a mistake is not remembered, and old answers end', async () => {
  let now = 0; const { asked, load } = server(new Error('no'), { data: 1 }), memory = makeMemory(load, () => now);
  await assert.rejects(memory.ask('/a', 0, () => {}).going);
  await memory.ask('/a', 0, () => {}).going;
  now = 11 * 60_000;
  assert.equal(memory.known('/a', 0), undefined);
  assert.equal(asked.length, 2);
});
