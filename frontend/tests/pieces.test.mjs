import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Pieces, apart, inSight, levelsAt, reachOf } from '../src/map/pieces.ts';

const wait = () => new Promise(done => setTimeout(done, 5));
const answer = (rows = [[0, 0, 1, 2, 3]], status = 200, headers = {}) => new Response(JSON.stringify({ level: 'far', rows }), { status, headers });

test('from far away only the side of the globe that faces the reader is asked for', () => {
  const reach = reachOf(1.5, 20, 1280, 760), names = inSight('far', { zoom: 1.5, lng: 80, lat: 20, reach });
  assert.equal(reach, 80);
  assert.ok(names.length > 20 && names.length < 50, String(names.length));          // of 72
  assert.deepEqual(names[0], { level: 'far', row: 3, column: 8 });                   // the piece in the middle comes first
  assert.ok(!names.some(name => name.row === 3 && [2, 3].includes(name.column)));
});
test('close by, fewer pieces are in sight, and they cross the 180 degree line', () => {
  assert.ok(reachOf(3.5, 0, 1280, 760) < 60);
  const names = inSight('near', { zoom: 5, lng: 179, lat: -17, reach: 9, edges: [172, -22, 186, -12] });
  assert.deepEqual(new Set(names.map(name => name.column)), new Set([35, 0]));
  assert.deepEqual(new Set(names.map(name => name.row)), new Set([6, 7]));
  assert.deepEqual(levelsAt(2), ['far']); assert.deepEqual(levelsAt(5), ['far', 'near']); assert.deepEqual(levelsAt(8), ['near', 'spots']);
});
test('pieces that a chosen country does not touch are left out', () => {
  const india = [68.1, 6.7, 97.4, 35.5];
  const names = inSight('far', { zoom: 1, lng: 80, lat: 20, reach: 80 }, india);
  assert.deepEqual(names.map(name => `${name.row}/${name.column}`).sort(), ['3/8', '3/9', '4/8', '4/9']);
  assert.deepEqual(inSight('near', { zoom: 5, lng: -179, lat: 0, reach: 9, edges: [-186, -5, -172, 5] }, [177, -19, 182, -12]), []);
});
test('distances are measured along the Earth', () => {
  assert.equal(Math.round(apart(0, 0, 180, 0)), 180); assert.equal(Math.round(apart(170, 0, -170, 0)), 20); assert.equal(Math.round(apart(0, 90, 77, 80)), 10);
});
test('requests for a view that the reader left are cancelled, and pieces are asked for once', async () => {
  const asked = [], cancelled = []; let open;
  const pieces = new Pieces(name => `${name.level}/${name.row}/${name.column}`, count => { open = count; },
    (address, { signal }) => new Promise((done, fail) => { asked.push(address); signal.addEventListener('abort', () => { cancelled.push(address); fail(new DOMException('', 'AbortError')); }); if (asked.length > 6) setTimeout(() => done(answer()), 1); }));
  pieces.look({ zoom: 2, lng: 80, lat: 20, reach: 40 });
  assert.equal(asked.length, 6);                                                       // six at a time
  pieces.look({ zoom: 3.9, lng: -100, lat: 45, reach: 3 });
  assert.equal(cancelled.length, 6);
  await wait();
  assert.equal(open, 0); assert.equal(asked.length, 6 + 1); assert.equal(pieces.fire().far.length, 1);
  pieces.look({ zoom: 3.9, lng: -100, lat: 45, reach: 3 });
  assert.equal(asked.length, 7);                                                       // nothing is asked for twice
});
test('a busy server is given time, and a refusal is said in words', async () => {
  let turn = 0, said = null;
  const pieces = new Pieces(() => 'x', (_, trouble) => { said ??= trouble; }, async () => ++turn === 1 ? answer([], 429, { 'Retry-After': '0.01' }) : new Response('{"detail":"Not possible."}', { status: 422 }));
  pieces.look({ zoom: 3.9, lng: 75, lat: 15, reach: 3 });
  await wait(); assert.equal(turn, 1); assert.equal(said, null);
  await new Promise(done => setTimeout(done, 40)); assert.equal(turn, 2); assert.equal(said, 'Not possible.');
  pieces.stop();
});
